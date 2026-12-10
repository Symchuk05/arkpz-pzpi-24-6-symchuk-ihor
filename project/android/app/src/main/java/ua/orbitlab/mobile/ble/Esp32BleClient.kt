package ua.orbitlab.mobile.ble

import android.Manifest
import android.annotation.SuppressLint
import android.bluetooth.BluetoothAdapter
import android.bluetooth.BluetoothDevice
import android.bluetooth.BluetoothGatt
import android.bluetooth.BluetoothGattCallback
import android.bluetooth.BluetoothGattCharacteristic
import android.bluetooth.BluetoothGattDescriptor
import android.bluetooth.BluetoothManager
import android.bluetooth.BluetoothProfile
import android.bluetooth.le.ScanCallback
import android.bluetooth.le.ScanResult
import android.bluetooth.le.ScanSettings
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import android.os.Handler
import android.os.Looper
import java.util.UUID
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

/**
 * Мінімальний BLE-клієнт для макета ESP32: сканування, підключення,
 * запис номера серії експерименту в characteristic вибору тесту.
 */
@SuppressLint("MissingPermission")
class Esp32BleClient(private val context: Context) {

    private val manager: BluetoothManager? =
        context.getSystemService(Context.BLUETOOTH_SERVICE) as? BluetoothManager
    private val adapter: BluetoothAdapter? = manager?.adapter
    private val mainHandler = Handler(Looper.getMainLooper())

    private val _devices = MutableStateFlow<List<BleDevice>>(emptyList())
    val devices: StateFlow<List<BleDevice>> = _devices.asStateFlow()

    private val _state = MutableStateFlow(BleState.IDLE)
    val state: StateFlow<BleState> = _state.asStateFlow()

    private val _status = MutableStateFlow("")
    val status: StateFlow<String> = _status.asStateFlow()

    private var scanning = false
    private var gatt: BluetoothGatt? = null
    private var serialCharacteristic: BluetoothGattCharacteristic? = null

    private val found = LinkedHashMap<String, BleDevice>()

    val isSupported: Boolean get() = adapter != null
    val isEnabled: Boolean get() = adapter?.isEnabled == true

    fun hasPermissions(): Boolean {
        val required = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            listOf(Manifest.permission.BLUETOOTH_SCAN, Manifest.permission.BLUETOOTH_CONNECT)
        } else {
            listOf(Manifest.permission.ACCESS_FINE_LOCATION)
        }
        return required.all { context.checkSelfPermission(it) == PackageManager.PERMISSION_GRANTED }
    }

    private val scanCallback = object : ScanCallback() {
        override fun onScanResult(callbackType: Int, result: ScanResult) {
            val device = result.device ?: return
            val name = device.name?.takeIf { it.isNotBlank() } ?: return
            val looksLikeMockup = name.startsWith(BleContract.DEVICE_NAME_PREFIX, ignoreCase = true) ||
                result.scanRecord?.serviceUuids?.any { it.uuid == BleContract.SERVICE } == true
            if (!looksLikeMockup) return
            found[device.address] = BleDevice(name, device.address, result.rssi)
            _devices.value = found.values.sortedByDescending { it.rssi }
        }

        override fun onScanFailed(errorCode: Int) {
            scanning = false
            _state.value = BleState.ERROR
            _status.value = "Сканування Bluetooth завершилося помилкою (код $errorCode)."
        }
    }

    fun startScan() {
        val client = adapter?.bluetoothLeScanner
        if (client == null) {
            _state.value = BleState.ERROR
            _status.value = "Bluetooth недоступний на цьому пристрої."
            return
        }
        if (scanning) return
        found.clear()
        _devices.value = emptyList()
        _status.value = ""
        val settings = ScanSettings.Builder()
            .setScanMode(ScanSettings.SCAN_MODE_LOW_LATENCY)
            .build()
        client.startScan(emptyList(), settings, scanCallback)
        scanning = true
        _state.value = BleState.SCANNING
        mainHandler.postDelayed(stopScanRunnable, 12_000)
    }

    private val stopScanRunnable = Runnable { stopScan() }

    fun stopScan() {
        if (!scanning) return
        mainHandler.removeCallbacks(stopScanRunnable)
        try {
            adapter?.bluetoothLeScanner?.stopScan(scanCallback)
        } catch (_: Exception) {
            // Адаптер міг вимкнутися під час сканування.
        }
        scanning = false
        if (_state.value == BleState.SCANNING) _state.value = BleState.IDLE
    }

    fun connect(address: String) {
        val device: BluetoothDevice = try {
            adapter?.getRemoteDevice(address)
        } catch (_: Exception) {
            null
        } ?: run {
            _state.value = BleState.ERROR
            _status.value = "Не вдалося відкрити пристрій $address."
            return
        }
        stopScan()
        disconnect()
        _state.value = BleState.CONNECTING
        _status.value = "Підключення до $address..."
        gatt = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
            device.connectGatt(context, false, gattCallback, BluetoothDevice.TRANSPORT_LE)
        } else {
            device.connectGatt(context, false, gattCallback)
        }
    }

    private val gattCallback = object : BluetoothGattCallback() {
        override fun onConnectionStateChange(gatt: BluetoothGatt, status: Int, newState: Int) {
            if (newState == BluetoothProfile.STATE_CONNECTED) {
                _state.value = BleState.CONNECTED
                _status.value = "Підключено. Пошук сервісу вибору тесту..."
                gatt.discoverServices()
            } else if (newState == BluetoothProfile.STATE_DISCONNECTED) {
                serialCharacteristic = null
                _state.value = BleState.DISCONNECTED
                _status.value = "З'єднання з макетом втрачено."
                try {
                    gatt.close()
                } catch (_: Exception) {
                }
                if (this@Esp32BleClient.gatt === gatt) this@Esp32BleClient.gatt = null
            }
        }

        override fun onServicesDiscovered(gatt: BluetoothGatt, status: Int) {
            val service = gatt.getService(BleContract.SERVICE)
            if (service == null) {
                _state.value = BleState.ERROR
                _status.value = "У пристрої немає сервісу вибору тесту. Перевірте прошивку."
                return
            }
            serialCharacteristic = service.getCharacteristic(BleContract.CHAR_SERIAL)
            if (serialCharacteristic == null) {
                _state.value = BleState.ERROR
                _status.value = "Немає characteristic для номера серії."
                return
            }
            enableStatusNotifications(gatt, service.getCharacteristic(BleContract.CHAR_STATUS))
            _status.value = "Макет готовий прийняти номер серії."
        }

        override fun onCharacteristicWrite(
            gatt: BluetoothGatt,
            characteristic: BluetoothGattCharacteristic,
            status: Int,
        ) {
            if (characteristic.uuid == BleContract.CHAR_SERIAL) {
                _status.value = if (status == BluetoothGatt.GATT_SUCCESS) {
                    "Номер серії передано макету."
                } else {
                    "Макет не прийняв номер серії (код $status)."
                }
            }
        }

        @Deprecated("Deprecated in API 33, старий шлях для Android 8-12")
        override fun onCharacteristicChanged(
            gatt: BluetoothGatt,
            characteristic: BluetoothGattCharacteristic,
        ) {
            handleNotify(characteristic.uuid, characteristic.value)
        }

        override fun onCharacteristicChanged(
            gatt: BluetoothGatt,
            characteristic: BluetoothGattCharacteristic,
            value: ByteArray,
        ) {
            handleNotify(characteristic.uuid, value)
        }
    }

    private fun handleNotify(uuid: UUID, value: ByteArray?) {
        if (uuid != BleContract.CHAR_STATUS || value == null) return
        val text = value.toString(Charsets.UTF_8).trim()
        if (text.isNotEmpty()) _status.value = "Макет: $text"
    }

    private fun enableStatusNotifications(gatt: BluetoothGatt, characteristic: BluetoothGattCharacteristic?) {
        characteristic ?: return
        try {
            gatt.setCharacteristicNotification(characteristic, true)
            val descriptor = characteristic.getDescriptor(
                UUID.fromString("00002902-0000-1000-8000-00805f9b34fb"),
            ) ?: return
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                gatt.writeDescriptor(descriptor, BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE)
            } else {
                @Suppress("DEPRECATION")
                descriptor.value = BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE
                @Suppress("DEPRECATION")
                gatt.writeDescriptor(descriptor)
            }
        } catch (_: Exception) {
            // Нотифікації не критичні: статус можна читати після запису.
        }
    }

    /** Повертає true, якщо запис поставлено в чергу GATT. */
    fun writeExperimentSerial(serial: String): Boolean {
        val gatt = gatt ?: run {
            _status.value = "Спочатку підключіться до макета."
            return false
        }
        val characteristic = serialCharacteristic ?: run {
            _status.value = "Сервіс вибору тесту ще не готовий."
            return false
        }
        return try {
            val payload = serial.toByteArray(Charsets.UTF_8)
            val queued = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                gatt.writeCharacteristic(
                    characteristic,
                    payload,
                    BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT,
                ) == BluetoothGatt.GATT_SUCCESS
            } else {
                @Suppress("DEPRECATION")
                characteristic.writeType = BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT
                @Suppress("DEPRECATION")
                characteristic.value = payload
                @Suppress("DEPRECATION")
                gatt.writeCharacteristic(characteristic)
            }
            _status.value = if (queued) "Передаю номер серії $serial..." else "Не вдалося почати запис."
            queued
        } catch (error: Exception) {
            _status.value = "Помилка запису: ${error.message ?: "невідома"}"
            false
        }
    }

    fun disconnect() {
        stopScan()
        serialCharacteristic = null
        try {
            gatt?.disconnect()
            gatt?.close()
        } catch (_: Exception) {
        }
        gatt = null
        if (_state.value != BleState.IDLE) {
            _state.value = BleState.IDLE
            _status.value = ""
        }
    }
}
