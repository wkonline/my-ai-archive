package com.cono.aftersales.ui

import android.graphics.BitmapFactory
import android.util.Base64
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.ui.unit.sp
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.draw.clip
import androidx.compose.material3.TextButton
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.AlertDialog
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material.icons.filled.Handyman
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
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
import androidx.compose.runtime.remember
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
    var showServer by remember { mutableStateOf(false) }

    PageSurface {
        Column(
            Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 24.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Spacer(Modifier.height(40.dp))
            Box(
                Modifier.size(76.dp).clip(CircleShape).background(IOS.Accent),
                contentAlignment = Alignment.Center,
            ) {
                Icon(
                    Icons.Filled.Handyman,
                    contentDescription = null,
                    tint = Color.White,
                    modifier = Modifier.size(32.dp),
                )
            }
            Spacer(Modifier.height(10.dp))
            Text("科诺", style = TextStyle(fontSize = 28.sp, fontWeight = FontWeight.Bold))
            Text(
                "售后服务管理",
                style = IOS.Subheadline,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            Spacer(Modifier.height(22.dp))

            LoginField(
                value = viewModel.username,
                onValueChange = { viewModel.username = it },
                placeholder = "用户名",
                keyboardOptions = KeyboardOptions(imeAction = ImeAction.Next),
            )
            Spacer(Modifier.height(14.dp))
            LoginField(
                value = viewModel.password,
                onValueChange = { viewModel.password = it },
                placeholder = "密码",
                visualTransformation = if (viewModel.showPassword) {
                    VisualTransformation.None
                } else {
                    PasswordVisualTransformation()
                },
                trailing = {
                    IconButton(onClick = { viewModel.showPassword = !viewModel.showPassword }) {
                        Icon(
                            if (viewModel.showPassword) Icons.Filled.VisibilityOff else Icons.Filled.Visibility,
                            contentDescription = null,
                            tint = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                },
                keyboardOptions = KeyboardOptions(
                    keyboardType = KeyboardType.Password,
                    imeAction = ImeAction.Next,
                ),
            )
            Spacer(Modifier.height(14.dp))
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                LoginField(
                    value = viewModel.captchaCode,
                    onValueChange = { viewModel.captchaCode = it },
                    placeholder = "验证码",
                    keyboardOptions = KeyboardOptions(imeAction = ImeAction.Done),
                    keyboardActions = KeyboardActions(onDone = { viewModel.login() }),
                    modifier = Modifier.weight(1f),
                )
                Box(
                    Modifier.size(width = 108.dp, height = 46.dp)
                        .clip(RoundedCornerShape(10.dp))
                        .background(MaterialTheme.colorScheme.surfaceVariant)
                        .clickable { viewModel.loadCaptcha() },
                    contentAlignment = Alignment.Center,
                ) {
                    val bitmap = viewModel.captchaBitmap
                    if (bitmap != null) {
                        Image(
                            bitmap = bitmap,
                            contentDescription = "验证码",
                            contentScale = ContentScale.Fit,
                            modifier = Modifier.fillMaxSize().padding(4.dp),
                        )
                    } else {
                        Text("刷新", style = IOS.Caption, color = IOS.Accent)
                    }
                }
            }

            viewModel.error?.let { message ->
                Spacer(Modifier.height(10.dp))
                Text(
                    message,
                    style = IOS.Caption,
                    color = MaterialTheme.colorScheme.error,
                    modifier = Modifier.fillMaxWidth(),
                )
            }

            Spacer(Modifier.height(22.dp))
            PrimaryButton(
                text = "登录",
                onClick = { viewModel.login() },
                enabled = true,
                loading = viewModel.loading,
            )

            Spacer(Modifier.height(18.dp))
            Row(
                Modifier.clickable { showServer = true }.padding(vertical = 6.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(4.dp),
            ) {
                Icon(
                    Icons.Filled.Settings,
                    contentDescription = null,
                    tint = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.size(12.dp),
                )
                Text(
                    viewModel.server,
                    style = IOS.Caption,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
            }
            Spacer(Modifier.height(20.dp))
        }
    }

    if (showServer) {
        AlertDialog(
            onDismissRequest = { showServer = false },
            title = { Text("服务器地址") },
            text = {
                OutlinedTextField(
                    value = viewModel.server,
                    onValueChange = { viewModel.server = it },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                )
            },
            confirmButton = {
                TextButton(onClick = {
                    showServer = false
                    viewModel.loadCaptcha()
                }) { Text("保存") }
            },
            dismissButton = {
                TextButton(onClick = { showServer = false }) { Text("取消") }
            },
        )
    }
}

@Composable
private fun LoginField(
    value: String,
    onValueChange: (String) -> Unit,
    placeholder: String,
    modifier: Modifier = Modifier,
    visualTransformation: VisualTransformation = VisualTransformation.None,
    trailing: @Composable (() -> Unit)? = null,
    keyboardOptions: KeyboardOptions = KeyboardOptions.Default,
    keyboardActions: KeyboardActions = KeyboardActions.Default,
) {
    OutlinedTextField(
        value = value,
        onValueChange = onValueChange,
        modifier = modifier.fillMaxWidth(),
        placeholder = {
            Text(placeholder, style = IOS.Subheadline, color = MaterialTheme.colorScheme.onSurfaceVariant)
        },
        singleLine = true,
        textStyle = IOS.Subheadline,
        shape = RoundedCornerShape(10.dp),
        visualTransformation = visualTransformation,
        trailingIcon = trailing,
        keyboardOptions = keyboardOptions,
        keyboardActions = keyboardActions,
        colors = OutlinedTextFieldDefaults.colors(
            focusedContainerColor = MaterialTheme.colorScheme.surfaceVariant,
            unfocusedContainerColor = MaterialTheme.colorScheme.surfaceVariant,
            focusedBorderColor = Color.Transparent,
            unfocusedBorderColor = Color.Transparent,
        ),
    )
}
