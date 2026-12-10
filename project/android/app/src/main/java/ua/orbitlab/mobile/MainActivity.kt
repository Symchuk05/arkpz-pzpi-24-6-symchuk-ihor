package ua.orbitlab.mobile

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Surface
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import ua.orbitlab.mobile.data.SessionStore
import ua.orbitlab.mobile.ui.OrbitViewModel
import ua.orbitlab.mobile.ui.screens.BleScreen
import ua.orbitlab.mobile.ui.screens.LoginScreen
import ua.orbitlab.mobile.ui.screens.MockupDetailScreen
import ua.orbitlab.mobile.ui.screens.MockupListScreen
import ua.orbitlab.mobile.ui.screens.PhotoCaptureScreen
import ua.orbitlab.mobile.ui.screens.QrCodeScreen
import ua.orbitlab.mobile.ui.screens.QrScannerScreen
import ua.orbitlab.mobile.ui.screens.SeriesScreen
import ua.orbitlab.mobile.ui.screens.SettingsScreen
import ua.orbitlab.mobile.ui.theme.OrbitLabTheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            val vm: OrbitViewModel = viewModel()
            val theme = vm.sessionState.theme
            val darkTheme = when (theme) {
                SessionStore.THEME_LIGHT -> false
                SessionStore.THEME_DARK -> true
                else -> isSystemInDarkTheme()
            }
            OrbitLabTheme(darkTheme = darkTheme) {
                Surface(Modifier.fillMaxSize()) {
                    OrbitLabNavHost(vm)
                }
            }
        }
    }
}

@Composable
private fun OrbitLabNavHost(vm: OrbitViewModel) {
    if (!vm.sessionLoaded) {
        Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
            CircularProgressIndicator()
        }
        return
    }

    val navController = rememberNavController()
    val startDestination = if (vm.sessionState.isLoggedIn) "mockups" else "login"

    LaunchedEffect(vm.navigateTo) {
        val route = vm.navigateTo ?: return@LaunchedEffect
        navController.navigate(route) {
            popUpTo(0) { inclusive = true }
            launchSingleTop = true
        }
        vm.consumeNavigation()
    }

    NavHost(navController = navController, startDestination = startDestination) {
        composable("login") {
            LoginScreen(vm)
        }
        composable("mockups") {
            LaunchedEffect(Unit) {
                if (vm.mockups.isEmpty()) vm.loadMockups()
            }
            MockupListScreen(
                vm = vm,
                onOpenMockup = { id ->
                    vm.mockups.firstOrNull { it.id == id }?.let { vm.openMockup(it) }
                    navController.navigate("mockup/$id")
                },
                onScan = { navController.navigate("scan") },
                onSettings = { navController.navigate("settings") },
            )
        }
        composable(
            route = "mockup/{id}",
            arguments = listOf(navArgument("id") { type = NavType.IntType }),
        ) {
            MockupDetailScreen(
                vm = vm,
                onOpenExperiment = { id -> navController.navigate("series/$id") },
                onShowQr = { navController.navigate("qr") },
                onBle = { navController.navigate("ble") },
                onBack = { navController.popBackStack() },
            )
        }
        composable("scan") {
            QrScannerScreen(
                vm = vm,
                onFound = { mockup ->
                    vm.openMockup(mockup)
                    navController.navigate("mockup/${mockup.id}") {
                        popUpTo("mockups")
                    }
                },
                onBack = { navController.popBackStack() },
            )
        }
        composable("qr") {
            QrCodeScreen(vm = vm, onBack = { navController.popBackStack() })
        }
        composable("ble") {
            BleScreen(vm = vm, onBack = { navController.popBackStack() })
        }
        composable(
            route = "series/{id}",
            arguments = listOf(navArgument("id") { type = NavType.IntType }),
        ) { entry ->
            val id = entry.arguments?.getInt("id") ?: 0
            SeriesScreen(
                vm = vm,
                experimentId = id,
                onTakePhoto = { navController.navigate("photo/$id") },
                onBle = { navController.navigate("ble") },
                onBack = { navController.popBackStack() },
            )
        }
        composable(
            route = "photo/{id}",
            arguments = listOf(navArgument("id") { type = NavType.IntType }),
        ) { entry ->
            val id = entry.arguments?.getInt("id") ?: 0
            PhotoCaptureScreen(
                vm = vm,
                experimentId = id,
                onSaved = { path ->
                    vm.attachPhoto(path)
                    navController.popBackStack()
                },
                onBack = { navController.popBackStack() },
            )
        }
        composable("settings") {
            SettingsScreen(vm = vm, onBack = { navController.popBackStack() })
        }
    }
}
