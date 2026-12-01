package com.meher.jawhar.design

import androidx.compose.runtime.Composable
import androidx.compose.runtime.SideEffect
import platform.UIKit.UIApplication
import platform.UIKit.UIStatusBarStyleDarkContent
import platform.UIKit.UIStatusBarStyleLightContent
import platform.UIKit.UIUserInterfaceStyle
import platform.UIKit.UIWindow
import platform.UIKit.UIWindowScene

@Composable
actual fun UpdateSystemBars(dark: Boolean) {
    SideEffect {
        val style = if (dark) UIUserInterfaceStyle.UIUserInterfaceStyleDark else UIUserInterfaceStyle.UIUserInterfaceStyleLight
        val statusBarStyle = if (dark) UIStatusBarStyleLightContent else UIStatusBarStyleDarkContent
        val app = UIApplication.sharedApplication
        app.setStatusBarStyle(statusBarStyle, animated = true)
        app.connectedScenes.forEach { scene ->
            val windowScene = scene as? UIWindowScene ?: return@forEach
            windowScene.windows.forEach { w ->
                val window = w as? UIWindow ?: return@forEach
                window.overrideUserInterfaceStyle = style
                window.rootViewController?.overrideUserInterfaceStyle = style
                window.rootViewController?.setNeedsStatusBarAppearanceUpdate()
            }
        }
    }
}

