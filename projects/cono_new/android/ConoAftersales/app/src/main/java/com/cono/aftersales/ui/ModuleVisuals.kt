package com.cono.aftersales.ui

import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.AccountBalance
import androidx.compose.material.icons.filled.AccountCircle
import androidx.compose.material.icons.filled.AccountTree
import androidx.compose.material.icons.filled.AdminPanelSettings
import androidx.compose.material.icons.filled.AssignmentReturn
import androidx.compose.material.icons.filled.Bolt
import androidx.compose.material.icons.filled.BusinessCenter
import androidx.compose.material.icons.filled.CalendarMonth
import androidx.compose.material.icons.filled.Campaign
import androidx.compose.material.icons.filled.ContentCopy
import androidx.compose.material.icons.filled.Description
import androidx.compose.material.icons.filled.EditNote
import androidx.compose.material.icons.filled.Folder
import androidx.compose.material.icons.filled.GridView
import androidx.compose.material.icons.filled.Handyman
import androidx.compose.material.icons.filled.Inventory2
import androidx.compose.material.icons.filled.Key
import androidx.compose.material.icons.filled.Label
import androidx.compose.material.icons.filled.ListAlt
import androidx.compose.material.icons.filled.LocalShipping
import androidx.compose.material.icons.filled.MoveToInbox
import androidx.compose.material.icons.filled.Outbox
import androidx.compose.material.icons.filled.Payments
import androidx.compose.material.icons.filled.Person
import androidx.compose.material.icons.filled.Receipt
import androidx.compose.material.icons.filled.Send
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material.icons.filled.Storage
import androidx.compose.material.icons.filled.ViewList
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector

/** 与 iOS AdminModule.icon / tint 对齐。 */
fun moduleIcon(key: String): ImageVector = when (key) {
    "contract" -> Icons.Filled.Description
    "contractProduct" -> Icons.Filled.ContentCopy
    "collection" -> Icons.Filled.Payments
    "invoice" -> Icons.Filled.Receipt
    "accounts" -> Icons.Filled.AccountBalance
    "plan" -> Icons.Filled.CalendarMonth
    "projectProgress" -> Icons.Filled.ListAlt
    "shippingDocs" -> Icons.Filled.Inventory2
    "powerModel" -> Icons.Filled.Bolt
    "menuColumns" -> Icons.Filled.ViewList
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
    "customer" -> Icons.Filled.Person
    "product" -> Icons.Filled.Inventory2
    "productCategory" -> Icons.Filled.GridView
    "warehouse" -> Icons.Filled.Inventory2
    "department" -> Icons.Filled.AccountTree
    "company" -> Icons.Filled.BusinessCenter
    "user" -> Icons.Filled.AccountCircle
    "role" -> Icons.Filled.AdminPanelSettings
    "announcement" -> Icons.Filled.Campaign
    "log" -> Icons.Filled.ListAlt
    "backup" -> Icons.Filled.Storage
    "accountVault" -> Icons.Filled.Key
    "systemSetting" -> Icons.Filled.Settings
    else -> Icons.Filled.GridView
}

fun moduleTint(key: String): Color = when (key) {
    "customer", "contract", "user" -> Color(0xFF1F7AF5)
    "product", "department", "role" -> Color(0xFF5957D6)
    "productCategory", "contractFile" -> Color(0xFF3399DB)
    "warehouse", "contractProduct" -> Color(0xFF33A68C)
    "company" -> Color(0xFF1A8CBF)
    "productLabel", "accountVault" -> Color(0xFFD97333)
    "accounts", "invoice" -> Color(0xFFE68C1A)
    "systemSetting" -> Color(0xFF596B80)
    "announcement" -> Color(0xFFE66B59)
    "log" -> Color(0xFF737F94)
    "backup" -> Color(0xFF4D8C99)
    "collection" -> IOS.Green
    "plan" -> IOS.Blue
    "projectProgress" -> IOS.Indigo
    "shippingDocs" -> IOS.Teal
    "powerModel" -> IOS.Orange
    "menuColumns" -> IOS.Gray
    "task" -> IOS.Orange
    "delivery" -> IOS.Green
    "service" -> IOS.Blue
    "servicedetail" -> IOS.Orange
    "returnProduct" -> IOS.Green
    "flowArchive" -> IOS.Purple
    "flowOut" -> IOS.Teal
    "flowReturn" -> IOS.Indigo
    else -> IOS.Accent
}

fun categoryIcon(key: String): ImageVector = when (key) {
    "grid" -> Icons.Filled.GridView
    "briefcase" -> Icons.Filled.BusinessCenter
    "factory" -> Icons.Filled.Inventory2
    "build" -> Icons.Filled.Handyman
    "settings" -> Icons.Filled.Settings
    else -> Icons.Filled.GridView
}
