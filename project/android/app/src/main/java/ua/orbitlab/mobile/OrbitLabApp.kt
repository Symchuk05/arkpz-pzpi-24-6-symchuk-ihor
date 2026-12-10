package ua.orbitlab.mobile

import android.app.Application
import ua.orbitlab.mobile.ble.Esp32BleClient
import ua.orbitlab.mobile.data.LocalStore
import ua.orbitlab.mobile.data.OrbitRepository
import ua.orbitlab.mobile.data.SessionStore

class AppContainer(application: Application) {
    val sessionStore = SessionStore(application)
    val localStore = LocalStore(application)
    val repository = OrbitRepository(sessionStore, localStore)
    val bleClient = Esp32BleClient(application)
}

class OrbitLabApp : Application() {
    lateinit var container: AppContainer
        private set

    override fun onCreate() {
        super.onCreate()
        container = AppContainer(this)
    }
}
