package com.cono.aftersales.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.AccountCircle
import androidx.compose.material.icons.filled.Build
import androidx.compose.material.icons.filled.BusinessCenter
import androidx.compose.material.icons.filled.Handyman
import androidx.compose.material.icons.filled.PieChart
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.ViewModel
import androidx.navigation.NavGraph.Companion.findStartDestination
import androidx.navigation.compose.NavHost
import androidx.navigation.navArgument
import androidx.navigation.NavType
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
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

private data class TabSpec(val label: String, val icon: ImageVector)

private val mainTabs = listOf(
    TabSpec("业务", Icons.Filled.BusinessCenter),
    TabSpec("生产", Icons.Filled.Build),
    TabSpec("售后", Icons.Filled.Handyman),
    TabSpec("统计", Icons.Filled.PieChart),
    TabSpec("我的", Icons.Filled.AccountCircle),
)

@Composable
fun MainShell(
    onOpenModule: (String) -> Unit,
    onOpenModuleDetail: (String, String) -> Unit,
    onOpenModuleForm: (String, String?) -> Unit,
    onEditProfile: () -> Unit,
    onChangePassword: () -> Unit,
    onServer: () -> Unit,
    onLoggedOut: () -> Unit,
    viewModel: MainViewModel = hiltViewModel(),
) {
    var tab by remember { mutableIntStateOf(0) }
    val user = viewModel.user
    Scaffold(
        containerColor = MaterialTheme.colorScheme.background,
        bottomBar = {
            IOSBottomBar(selected = tab, onSelect = { tab = it })
        },
    ) { padding ->
        Box(Modifier.padding(padding).fillMaxSize()) {
            when (tab) {
                0 -> HubScreen(
                    title = "业务",
                    allowedKeys = listOf("contract", "contractProduct", "collection", "invoice"),
                    user = user,
                    onOpenDetail = onOpenModuleDetail,
                    onOpenForm = onOpenModuleForm,
                )
                1 -> HubScreen(
                    title = "生产交付",
                    allowedKeys = listOf("plan", "projectProgress", "task", "delivery", "shippingDocs"),
                    user = user,
                    onOpenDetail = onOpenModuleDetail,
                    onOpenForm = onOpenModuleForm,
                )
                2 -> HubScreen(
                    title = "售后",
                    allowedKeys = listOf("service", "servicedetail", "returnProduct", "flowArchive", "flowOut", "flowReturn"),
                    user = user,
                    onOpenDetail = onOpenModuleDetail,
                    onOpenForm = onOpenModuleForm,
                )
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
private fun IOSBottomBar(selected: Int, onSelect: (Int) -> Unit) {
    Column(
        Modifier.fillMaxWidth()
            .background(MaterialTheme.colorScheme.surface)
            .navigationBarsPadding(),
    ) {
        HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.6f))
        Row(
            Modifier.fillMaxWidth().padding(top = 6.dp, bottom = 6.dp),
            horizontalArrangement = Arrangement.SpaceAround,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            mainTabs.forEachIndexed { index, item ->
                val active = index == selected
                val tint = if (active) IOS.Accent else MaterialTheme.colorScheme.onSurfaceVariant
                Column(
                    Modifier.weight(1f).clickable { onSelect(index) }.padding(vertical = 2.dp),
                    horizontalAlignment = Alignment.CenterHorizontally,
                    verticalArrangement = Arrangement.spacedBy(2.dp),
                ) {
                    Icon(item.icon, contentDescription = item.label, tint = tint, modifier = Modifier.size(24.dp))
                    Text(item.label, style = IOS.Caption2.copy(fontSize = 10.sp), color = tint)
                }
            }
        }
    }
}

@Composable
private fun HubScreen(
    title: String,
    allowedKeys: List<String>,
    user: UserInfo?,
    onOpenDetail: (String, String) -> Unit,
    onOpenForm: (String, String?) -> Unit,
) {
    val modules = remember(allowedKeys, user) {
        allowedKeys.mapNotNull { key -> ModuleCatalog.all.firstOrNull { it.key == key && it.visible(user) } }
    }
    Column(Modifier.fillMaxSize().background(pageGradientBrush())) {
        LargeTitle(title)
        if (modules.isEmpty()) {
            Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                Text(
                    "当前账号没有${title}模块的权限。",
                    style = IOS.Subheadline,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
            return@Column
        }
        val nav = rememberNavController()
        var selection by remember(modules) { mutableStateOf(modules.first().key) }
        ModuleTabBar(
            items = modules.map { ModuleTabItem(it.key, it.title, moduleIcon(it.key), moduleTint(it.key)) },
            selection = selection,
            onSelect = { key ->
                if (key != selection) {
                    selection = key
                    nav.navigate("module/$key") {
                        popUpTo(nav.graph.findStartDestination().id) { inclusive = false }
                    }
                }
            },
        )
        NavHost(
            navController = nav,
            startDestination = "module/${modules.first().key}",
            modifier = Modifier.weight(1f),
        ) {
            composable(
                route = "module/{moduleKey}",
                arguments = listOf(navArgument("moduleKey") { type = NavType.StringType }),
            ) { entry ->
                val moduleKey = entry.arguments?.getString("moduleKey") ?: modules.first().key
                ModuleListScreen(
                    moduleKey = moduleKey,
                    onBack = {},
                    onOpenDetail = { id -> onOpenDetail(moduleKey, id) },
                    onOpenForm = { id -> onOpenForm(moduleKey, id) },
                    inline = true,
                )
            }
        }
    }
}
