package id.bgap.pos

import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onNodeWithText
import org.junit.Rule
import org.junit.Test

class AppLaunchTest {
    @get:Rule val composeRule = createAndroidComposeRule<MainActivity>()
    @Test fun loginScreenIsDisplayed() {
        composeRule.onNodeWithText("BGAP POS").assertIsDisplayed()
        composeRule.onNodeWithText("Login").assertIsDisplayed()
    }
}
