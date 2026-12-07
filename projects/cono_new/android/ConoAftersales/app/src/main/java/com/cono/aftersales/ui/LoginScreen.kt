package com.cono.aftersales.ui

import android.graphics.BitmapFactory
import android.util.Base64
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Visibility
import androidx.compose.material.icons.filled.VisibilityOff
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.cono.aftersales.data.CaptchaResponse
import com.cono.aftersales.data.ConoRepository
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.launch
import javax.inject.Inject

@HiltViewModel
class LoginViewModel @Inject constructor(private val repo: ConoRepository) : ViewModel() {
    var server by mutableStateOf(repo.session.serverUrl)
    var username by mutableStateOf("")
    var password by mutableStateOf("")
    var captchaCode by mutableStateOf("")
    var captcha by mutableStateOf<CaptchaResponse?>(null)
    var captchaBitmap by mutableStateOf<ImageBitmap?>(null)
    var loading by mutableStateOf(false)
    var error by mutableStateOf<String?>(null)
    var loggedIn by mutableStateOf(false)
    var showPassword by mutableStateOf(false)

    init {
        loadCaptcha()
    }

    fun loadCaptcha() {
        viewModelScope.launch {
            runCatching { repo.captcha() }
                .onSuccess {
                    captcha = it
                    captchaBitmap = decodeBase64(it.image)
                }
                .onFailure { error = it.message ?: "验证码加载失败" }
        }
    }

    fun login() {
        if (loading) return
        error = null
        val key = captcha?.key
        if (key == null) {
            error = "验证码未加载"
            return
        }
        if (username.isBlank() || password.isBlank() || captchaCode.isBlank()) {
            error = "请填写用户名、密码和验证码"
            return
        }
        repo.session.serverUrl = server
        loading = true
        viewModelScope.launch {
            try {
                val response = repo.login(username.trim(), password, key, captchaCode.trim())
                repo.session.save(response)
                loggedIn = true
            } catch (e: Exception) {
                error = e.message ?: "登录失败"
                loadCaptcha()
                captchaCode = ""
            } finally {
                loading = false
            }
        }
    }

    private fun decodeBase64(image: String): ImageBitmap? {
        val data = image.substringAfter("base64,", image)
        return runCatching {
            val bytes = Base64.decode(data, Base64.DEFAULT)
            BitmapFactory.decodeByteArray(bytes, 0, bytes.size)?.asImageBitmap()
        }.getOrNull()
    }
}

@Composable
fun LoginScreen(onLoggedIn: () -> Unit, viewModel: LoginViewModel = hiltViewModel()) {
    LaunchedEffect(viewModel.loggedIn) {
        if (viewModel.loggedIn) onLoggedIn()
    }
    Surface(Modifier.fillMaxSize(), color = MaterialTheme.colorScheme.background) {
        Column(
            Modifier.fillMaxSize()
                .background(
                    Brush.verticalGradient(
                        listOf(
                            MaterialTheme.colorScheme.primary.copy(alpha = 0.14f),
                            MaterialTheme.colorScheme.background,
                        ),
                    ),
                )
                .padding(24.dp)
                .verticalScroll(rememberScrollState()),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.Center,
        ) {
            Text(
                "科诺",
                style = MaterialTheme.typography.headlineLarge,
                fontWeight = FontWeight.Bold,
                color = MaterialTheme.colorScheme.primary,
            )
            Text(
                "智能管理平台",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            Spacer(Modifier.height(24.dp))
            Card(shape = RoundedCornerShape(20.dp), modifier = Modifier.fillMaxWidth()) {
                Column(Modifier.padding(20.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                    OutlinedTextField(
                        value = viewModel.server,
                        onValueChange = { viewModel.server = it },
                        label = { Text("服务器地址") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                    )
                    OutlinedTextField(
                        value = viewModel.username,
                        onValueChange = { viewModel.username = it },
                        label = { Text("用户名") },
                        singleLine = true,
                        keyboardOptions = KeyboardOptions(imeAction = ImeAction.Next),
                        modifier = Modifier.fillMaxWidth(),
                    )
                    OutlinedTextField(
                        value = viewModel.password,
                        onValueChange = { viewModel.password = it },
                        label = { Text("密码") },
                        singleLine = true,
                        visualTransformation = if (viewModel.showPassword) {
                            VisualTransformation.None
                        } else {
                            PasswordVisualTransformation()
                        },
                        trailingIcon = {
                            IconButton(onClick = { viewModel.showPassword = !viewModel.showPassword }) {
                                Icon(
                                    if (viewModel.showPassword) Icons.Filled.VisibilityOff else Icons.Filled.Visibility,
                                    contentDescription = null,
                                )
                            }
                        },
                        keyboardOptions = KeyboardOptions(
                            keyboardType = KeyboardType.Password,
                            imeAction = ImeAction.Next,
                        ),
                        modifier = Modifier.fillMaxWidth(),
                    )
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        OutlinedTextField(
                            value = viewModel.captchaCode,
                            onValueChange = { viewModel.captchaCode = it },
                            label = { Text("验证码") },
                            singleLine = true,
                            keyboardOptions = KeyboardOptions(imeAction = ImeAction.Done),
                            keyboardActions = KeyboardActions(onDone = { viewModel.login() }),
                            modifier = Modifier.weight(1f),
                        )
                        viewModel.captchaBitmap?.let { bitmap ->
                            Image(
                                bitmap = bitmap,
                                contentDescription = "验证码",
                                modifier = Modifier.size(width = 110.dp, height = 52.dp),
                            )
                        }
                        IconButton(onClick = { viewModel.loadCaptcha() }) {
                            Icon(Icons.Filled.Refresh, contentDescription = "刷新验证码")
                        }
                    }
                    viewModel.error?.let { Text(it, color = MaterialTheme.colorScheme.error) }
                    Button(
                        onClick = { viewModel.login() },
                        enabled = !viewModel.loading,
                        modifier = Modifier.fillMaxWidth(),
                    ) {
                        if (viewModel.loading) {
                            CircularProgressIndicator(Modifier.size(20.dp), strokeWidth = 2.dp)
                        } else {
                            Text("登录")
                        }
                    }
                }
            }
            Spacer(Modifier.height(16.dp))
            Text(
                "手机需要与服务器在同一局域网",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
    }
}
