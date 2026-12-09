package com.cono.aftersales.ui

import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.ViewModel
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import com.cono.aftersales.data.SessionStore
import dagger.hilt.android.lifecycle.HiltViewModel
import javax.inject.Inject

@HiltViewModel
class AppViewModel @Inject constructor(val session: SessionStore) : ViewModel()

@Composable
fun ConoNavHost() {
    val nav = rememberNavController()
    val vm: AppViewModel = hiltViewModel()
    val start = if (vm.session.isLoggedIn) "main" else "login"

    LaunchedEffect(Unit) {
        vm.session.authExpired.collect {
            nav.navigate("login") {
                popUpTo(0) { inclusive = true }
            }
        }
    }

    NavHost(navController = nav, startDestination = start) {
        composable("login") {
            LoginScreen(
                onLoggedIn = {
                    nav.navigate("main") {
                        popUpTo("login") { inclusive = true }
                    }
                },
            )
        }
        composable("main") {
            MainShell(
                onOpenModule = { nav.navigate("module/$it") },
                onOpenModuleDetail = { key, id -> nav.navigate("module/$key/detail/$id") },
                onOpenModuleForm = { key, id ->
                    nav.navigate("module/$key/form" + (id?.let { "?recordId=$it" } ?: ""))
                },
                onEditProfile = { nav.navigate("profile/edit") },
                onChangePassword = { nav.navigate("profile/password") },
                onServer = { nav.navigate("profile/server") },
                onLoggedOut = {
                    nav.navigate("login") {
                        popUpTo(0) { inclusive = true }
                    }
                },
            )
        }
        composable("module/{moduleKey}") { entry ->
            val moduleKey = entry.arguments?.getString("moduleKey") ?: ""
            ModuleListScreen(
                moduleKey = moduleKey,
                onBack = { nav.popBackStack() },
                onOpenDetail = { id -> nav.navigate("module/$moduleKey/detail/$id") },
                onOpenForm = { id ->
                    nav.navigate("module/$moduleKey/form" + (id?.let { "?recordId=$it" } ?: ""))
                },
            )
        }
        composable("module/{moduleKey}/detail/{recordId}") { entry ->
            val moduleKey = entry.arguments?.getString("moduleKey") ?: ""
            val recordId = entry.arguments?.getString("recordId") ?: ""
            ModuleDetailScreen(
                onBack = { nav.popBackStack() },
                onEdit = { id -> nav.navigate("module/$moduleKey/form?recordId=$id") },
                onDeleted = { nav.popBackStack() },
                onOpenUserPermission = { userId -> nav.navigate("user-permission/$userId") },
                onOpenRolePermission = { roleId, roleKey -> nav.navigate("role-permission/$roleId/$roleKey") },
            )
        }
        composable(
            route = "module/{moduleKey}/form?recordId={recordId}",
            arguments = listOf(
                navArgument("moduleKey") { type = NavType.StringType },
                navArgument("recordId") {
                    type = NavType.StringType
                    nullable = true
                    defaultValue = null
                },
            ),
        ) { entry ->
            val moduleKey = entry.arguments?.getString("moduleKey") ?: ""
            ModuleFormScreen(
                onBack = { nav.popBackStack() },
                onSaved = { nav.popBackStack() },
            )
        }
        composable("profile/edit") {
            ProfileEditScreen(onBack = { nav.popBackStack() })
        }
        composable("profile/password") {
            PasswordChangeScreen(onBack = { nav.popBackStack() })
        }
        composable("profile/server") {
            ServerSettingScreen(
                onBack = { nav.popBackStack() },
                onLoggedOut = {
                    nav.navigate("login") {
                        popUpTo(0) { inclusive = true }
                    }
                },
            )
        }
        composable("user-permission/{userId}") { entry ->
            val userId = entry.arguments?.getString("userId") ?: ""
            UserPermissionScreen(onBack = { nav.popBackStack() })
        }
        composable("role-permission/{roleId}/{roleKey}") { entry ->
            val roleId = entry.arguments?.getString("roleId") ?: ""
            val roleKey = entry.arguments?.getString("roleKey") ?: ""
            RolePermissionScreen(onBack = { nav.popBackStack() })
        }
    }
}
