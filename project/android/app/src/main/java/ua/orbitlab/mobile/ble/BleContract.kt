package ua.orbitlab.mobile.ble

import java.util.UUID

/**
 * GATT-контракт навчального макета ESP32.
 *
 * Сервіс вибору тесту: телефон пише номер серії експерименту, макет підтверджує
 * статус у characteristic з notify. UUID узгоджуються з прошивкою ESP32
 * (див. README, розділ "BLE-контракт").
 */
object BleContract {
    val SERVICE: UUID = UUID.fromString("6f1e0001-8b1a-4c8e-9f2d-1a2b3c4d5e6f")
    val CHAR_SERIAL: UUID = UUID.fromString("6f1e0002-8b1a-4c8e-9f2d-1a2b3c4d5e6f")
    val CHAR_STATUS: UUID = UUID.fromString("6f1e0003-8b1a-4c8e-9f2d-1a2b3c4d5e6f")

    const val DEVICE_NAME_PREFIX = "OrbitLab"
}

data class BleDevice(
    val name: String,
    val address: String,
    val rssi: Int,
)

enum class BleState {
    IDLE,
    SCANNING,
    CONNECTING,
    CONNECTED,
    DISCONNECTED,
    ERROR,
}
