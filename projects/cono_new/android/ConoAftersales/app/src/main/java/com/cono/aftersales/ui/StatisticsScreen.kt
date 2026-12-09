package com.cono.aftersales.ui

import androidx.compose.foundation.background
import androidx.compose.ui.unit.sp
import androidx.compose.ui.text.TextStyle
import androidx.compose.material.icons.filled.PieChart
import androidx.compose.material.icons.filled.Person
import androidx.compose.material.icons.filled.BarChart
import androidx.compose.material.icons.Icons
import androidx.compose.ui.draw.clip
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.cono.aftersales.data.ConoRepository
import com.patrykandpatrick.vico.compose.cartesian.CartesianChartHost
import com.patrykandpatrick.vico.compose.cartesian.axis.rememberBottom
import com.patrykandpatrick.vico.compose.cartesian.axis.rememberStart
import com.patrykandpatrick.vico.core.cartesian.axis.HorizontalAxis
import com.patrykandpatrick.vico.core.cartesian.axis.VerticalAxis
import com.patrykandpatrick.vico.compose.cartesian.layer.rememberColumnCartesianLayer
import com.patrykandpatrick.vico.compose.cartesian.rememberCartesianChart
import com.patrykandpatrick.vico.core.cartesian.data.CartesianChartModelProducer
import com.patrykandpatrick.vico.core.cartesian.data.CartesianValueFormatter
import com.patrykandpatrick.vico.core.cartesian.data.columnSeries
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.launch
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.doubleOrNull
import kotlinx.serialization.json.intOrNull
import javax.inject.Inject

@HiltViewModel
class StatisticsViewModel @Inject constructor(private val repo: ConoRepository) : ViewModel() {
    var loading by mutableStateOf(true)
        private set
    var error by mutableStateOf<String?>(null)
        private set
    var yearLabels by mutableStateOf<List<String>>(emptyList())
        private set
    var yearValues by mutableStateOf<List<Double>>(emptyList())
        private set
    var pieLabels by mutableStateOf<List<String>>(emptyList())
        private set
    var pieValues by mutableStateOf<List<Double>>(emptyList())
        private set
    var salesman by mutableStateOf<List<Pair<String, Double>>>(emptyList())
        private set
    var metrics by mutableStateOf<List<Pair<String, String>>>(emptyList())
        private set

    init {
        load()
    }

    fun load() {
        loading = true
        error = null
        viewModelScope.launch {
            try {
                val home = repo.home()
                val charts = (home as? JsonObject)?.get("charts") as? JsonObject
                yearLabels = strings(charts?.get("year_labels"))
                yearValues = doubles(charts?.get("year_values"))
                pieLabels = strings(charts?.get("pie_labels"))
                pieValues = doubles(charts?.get("pie_values"))
                val m = (home as? JsonObject)?.get("metrics") as? JsonObject
                metrics = listOf(
                    "年度合同额" to money(m?.get("year_contract_amount")),
                    "年度合同数" to intText(m?.get("year_contract_count")),
                    "本季回款" to money(m?.get("quarter_collection_amount")),
                    "本月发货" to intText(m?.get("month_delivery_qty")),
                    "客户数" to intText(m?.get("customer_count")),
                )
                val chartsJson = repo.contractCharts() as? JsonObject
                val points = chartsJson?.get("salesman") as? JsonArray
                salesman = points?.mapNotNull { item ->
                    val obj = item as? JsonObject ?: return@mapNotNull null
                    val name = obj["name"]?.jsonPrimitive()?.contentOrNull ?: return@mapNotNull null
                    val value = obj["value"]?.jsonPrimitive()?.doubleOrNull ?: 0.0
                    name to value
                } ?: emptyList()
            } catch (e: Exception) {
                error = e.message ?: "加载失败"
            } finally {
                loading = false
            }
        }
    }

    private fun strings(element: JsonElement?): List<String> =
        (element as? JsonArray)?.mapNotNull { (it as? JsonPrimitive)?.contentOrNull } ?: emptyList()

    private fun doubles(element: JsonElement?): List<Double> =
        (element as? JsonArray)?.mapNotNull { (it as? JsonPrimitive)?.doubleOrNull } ?: emptyList()

    private fun money(element: JsonElement?): String {
        val value = (element as? JsonPrimitive)?.doubleOrNull ?: 0.0
        return "¥" + String.format("%,.0f", value)
    }

    private fun intText(element: JsonElement?): String =
        ((element as? JsonPrimitive)?.intOrNull ?: 0).toString()
}

private fun JsonElement.jsonPrimitive(): JsonPrimitive? = this as? JsonPrimitive

@Composable
fun StatisticsScreen(viewModel: StatisticsViewModel = hiltViewModel()) {
    when {
        viewModel.loading -> LoadingView()
        viewModel.error != null -> ErrorView(viewModel.error!!) { viewModel.load() }
        else -> PageSurface {
            Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState())) {
                LargeTitle("统计")
                Column(
                    Modifier.padding(16.dp),
                    verticalArrangement = Arrangement.spacedBy(16.dp),
                ) {
                    if (viewModel.metrics.isNotEmpty()) {
                        MetricGrid(viewModel.metrics)
                    }
                    if (viewModel.yearValues.isNotEmpty()) {
                        SectionCard("企业年度业绩", Icons.Filled.BarChart) {
                            AnnualChart(viewModel.yearLabels, viewModel.yearValues)
                        }
                    }
                    if (viewModel.pieValues.isNotEmpty()) {
                        SectionCard("客户销售占比", Icons.Filled.PieChart) {
                            ShareList(viewModel.pieLabels, viewModel.pieValues, IOS.Blue)
                        }
                    }
                    if (viewModel.salesman.isNotEmpty()) {
                        SectionCard("业务员业绩", Icons.Filled.Person) {
                            ShareList(
                                viewModel.salesman.map { it.first },
                                viewModel.salesman.map { it.second },
                                IOS.Green,
                            )
                        }
                    }
                }
            }
        }
    }
}

private val metricColors = listOf(IOS.Blue, IOS.Green, IOS.Orange, IOS.Purple, IOS.Pink)

@Composable
private fun MetricGrid(metrics: List<Pair<String, String>>) {
    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
        metrics.chunked(2).forEachIndexed { rowIndex, row ->
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                row.forEachIndexed { columnIndex, (label, value) ->
                    MetricTile(
                        title = label,
                        value = value,
                        color = metricColors[(rowIndex * 2 + columnIndex) % metricColors.size],
                        modifier = Modifier.weight(1f),
                    )
                }
                if (row.size == 1) Box(Modifier.weight(1f))
            }
        }
    }
}

@Composable
private fun MetricTile(title: String, value: String, color: Color, modifier: Modifier = Modifier) {
    Column(
        modifier.clip(RoundedCornerShape(14.dp))
            .background(MaterialTheme.colorScheme.surface)
            .border(1.dp, MaterialTheme.colorScheme.onSurface.copy(alpha = 0.045f), RoundedCornerShape(14.dp))
            .padding(14.dp),
        verticalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        Text(title, style = IOS.Caption, color = MaterialTheme.colorScheme.onSurfaceVariant)
        Text(
            value,
            style = TextStyle(fontSize = 20.sp, fontWeight = FontWeight.Bold),
            color = color,
            maxLines = 1,
        )
    }
}

@Composable
private fun AnnualChart(labels: List<String>, values: List<Double>) {
    val modelProducer = remember { CartesianChartModelProducer() }
    LaunchedEffect(values) {
        modelProducer.runTransaction {
            columnSeries { series(values) }
        }
    }
    val bottomFormatter = CartesianValueFormatter { _, value, _ ->
        labels.getOrElse(value.toInt()) { "" }
    }
    CartesianChartHost(
        chart = rememberCartesianChart(
            rememberColumnCartesianLayer(),
            startAxis = VerticalAxis.rememberStart(),
            bottomAxis = HorizontalAxis.rememberBottom(valueFormatter = bottomFormatter),
        ),
        modelProducer = modelProducer,
        modifier = Modifier.fillMaxWidth().height(220.dp),
    )
}

@Composable
private fun ShareList(labels: List<String>, values: List<Double>, color: Color) {
    val total = values.sum().takeIf { it > 0 } ?: 1.0
    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
        labels.forEachIndexed { index, label ->
            val value = values.getOrElse(index) { 0.0 }
            val ratio = (value / total).toFloat().coerceIn(0f, 1f)
            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Row(
                    Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                ) {
                    Text(label, style = MaterialTheme.typography.bodyMedium, maxLines = 1)
                    Text(
                        String.format("%.1f%%", ratio * 100),
                        style = MaterialTheme.typography.bodySmall,
                        color = color,
                    )
                }
                Box(
                    Modifier.fillMaxWidth().height(8.dp)
                        .background(MaterialTheme.colorScheme.surfaceVariant, RoundedCornerShape(4.dp)),
                ) {
                    Box(
                        Modifier.fillMaxWidth(ratio).height(8.dp)
                            .background(color, RoundedCornerShape(4.dp)),
                    )
                }
            }
        }
    }
}
