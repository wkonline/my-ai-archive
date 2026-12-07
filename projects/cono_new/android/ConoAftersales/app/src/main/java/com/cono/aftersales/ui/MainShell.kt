package com.cono.aftersales.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.AccountBalance
import androidx.compose.material.icons.filled.AssignmentReturn
import androidx.compose.material.icons.filled.Build
import androidx.compose.material.icons.filled.BusinessCenter
import androidx.compose.material.icons.filled.CalendarMonth
import androidx.compose.material.icons.filled.ChevronRight
import androidx.compose.material.icons.filled.ContentCopy
import androidx.compose.material.icons.filled.Description
import androidx.compose.material.icons.filled.EditNote
import androidx.compose.material.icons.filled.Folder
import androidx.compose.material.icons.filled.Handyman
import androidx.compose.material.icons.filled.Inventory2
import androidx.compose.material.icons.filled.Label
import androidx.compose.material.icons.filled.LocalShipping
import androidx.compose.material.icons.filled.MoveToInbox
import androidx.compose.material.icons.filled.Outbox
import androidx.compose.material.icons.filled.Payments
import androidx.compose.material.icons.filled.Person
import androidx.compose.material.icons.filled.PieChart
import androidx.compose.material.icons.filled.Receipt
import androidx.compose.material.icons.filled.Send
import androidx.compose.material.icons.filled.Handyman
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.ViewModel
import com.cono.aftersales.data.ModuleCategory
import com.cono.aftersales.data.SessionStore
import com.cono.aftersales.data.UserInfo
import com.cono.aftersales.modules.ModuleCatalog
import dagger.hilt.android.lifecycle.HiltViewModel
import javax.inject.Inject

@HiltViewModel
class MainViewModel @Inject constructor(val session: SessionStore) : ViewModel() {
    val user: UserInfo? get() = session.user

    fun logout() {
        session.clearSession()
    }
}

@Composable
fun MainShell(
    onOpenModule: (String) -> Unit,
    onEditProfile: () -> Unit,
    onChangePassword: () -> Unit,
    onServer: () -> Unit,
    onLoggedOut: () -> Unit,
    viewModel: MainViewModel = hiltViewModel(),
) {
    var tab by remember { mutableIntStateOf(0) }
    val user = viewModel.user
    Scaffold(
        bottomBar = {
            NavigationBar {
                NavigationBarItem(
                    selected = tab == 0,
                    onClick = { tab = 0 },
                    icon = { Icon(Icons.Filled.BusinessCenter, contentDescription = null) },
                    label = { Text("业务") },
                )
                NavigationBarItem(
                    selected = tab == 1,
                    onClick = { tab = 1 },
                    icon = { Icon(Icons.Filled.Build, contentDescription = null) },
                    label = { Text("生产") },
                )
                NavigationBarItem(
                    selected = tab == 2,
                    onClick = { tab = 2 },
                    icon = { Icon(Icons.Filled.Handyman, contentDescription = null) },
                    label = { Text("售后") },
                )
                NavigationBarItem(
                    selected = tab == 3,
                    onClick = { tab = 3 },
                    icon = { Icon(Icons.Filled.PieChart, contentDescription = null) },
                    label = { Text("统计") },
                )
                NavigationBarItem(
                    selected = tab == 4,
                    onClick = { tab = 4 },
                    icon = { Icon(Icons.Filled.Person, contentDescription = null) },
                    label = { Text("我的") },
                )
            }
        },
    ) { padding ->
        Box(Modifier.padding(padding).fillMaxSize()) {
            when (tab) {
                0 -> HubScreen(ModuleCategory.Business, "业务", user, onOpenModule)
                1 -> HubScreen(ModuleCategory.Production, "生产", user, onOpenModule)
                2 -> HubScreen(ModuleCategory.Service, "售后", user, onOpenModule)
                3 -> StatisticsScreen()
                4 -> ProfileScreen(
                    user = user,
                    serverUrl = viewModel.session.serverUrl,
                    onOpenModule = onOpenModule,
                    onEditProfile = onEditProfile,
                    onChangePassword = onChangePassword,
                    onServer = onServer,
                    onLogout = {
                        viewModel.logout()
                        onLoggedOut()
                    },
                )
            }
        }
    }
}

@Composable
private fun HubScreen(
    category: ModuleCategory,
    title: String,
    user: UserInfo?,
    onOpenModule: (String) -> Unit,
) {
    val modules = ModuleCatalog.forCategory(category, user)
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState())) {
        Box(
            Modifier.fillMaxWidth()
                .background(ConoGradient)
                .padding(horizontal = 20.dp, vertical = 20.dp),
        ) {
            Text(
                title,
                style = MaterialTheme.typography.headlineMedium,
                fontWeight = FontWeight.Bold,
                color = Color.White,
            )
        }
        Column(
            Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            if (modules.isEmpty()) {
                Text("暂无可访问的${title}模块", color = MaterialTheme.colorScheme.onSurfaceVariant)
            } else {
                modules.forEach { module ->
                    HubTile(
                        title = module.title,
                        subtitle = module.subtitle,
                        icon = iconFor(module.key),
                        onClick = { onOpenModule(module.key) },
                    )
                }
            }
        }
    }
}

private fun iconFor(key: String) = when (key) {
    "contract" -> Icons.Filled.Description
    "contractProduct" -> Icons.Filled.ContentCopy
    "collection" -> Icons.Filled.Payments
    "invoice" -> Icons.Filled.Receipt
    "accounts" -> Icons.Filled.AccountBalance
    "plan" -> Icons.Filled.CalendarMonth
    "task" -> Icons.Filled.Send
    "delivery" -> Icons.Filled.LocalShipping
    "contractFile" -> Icons.Filled.Folder
    "productLabel" -> Icons.Filled.Label
    "service" -> Icons.Filled.Handyman
    "servicedetail" -> Icons.Filled.EditNote
    "returnProduct" -> Icons.Filled.AssignmentReturn
    "flowArchive" -> Icons.Filled.Inventory2
    "flowOut" -> Icons.Filled.Outbox
    "flowReturn" -> Icons.Filled.MoveToInbox
    else -> Icons.Filled.ChevronRight
}
