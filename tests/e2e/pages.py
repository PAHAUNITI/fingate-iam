from __future__ import annotations

from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait


class BasePage:
    """Base Selenium Page Object with explicit waits."""

    def __init__(self, driver: WebDriver, timeout: float = 10.0) -> None:
        self.driver = driver
        self.wait = WebDriverWait(driver, timeout)

    def by_testid(self, test_id: str) -> tuple[str, str]:
        return (By.CSS_SELECTOR, f'[data-testid="{test_id}"]')

    def click(self, test_id: str) -> None:
        el = self.wait.until(EC.element_to_be_clickable(self.by_testid(test_id)))
        el.click()

    def fill(self, test_id: str, value: str) -> None:
        el = self.wait.until(EC.visibility_of_element_located(self.by_testid(test_id)))
        el.clear()
        el.send_keys(value)

    def text_of(self, test_id: str) -> str:
        el = self.wait.until(EC.visibility_of_element_located(self.by_testid(test_id)))
        return el.text

    def is_present(self, test_id: str) -> bool:
        return len(self.driver.find_elements(*self.by_testid(test_id))) > 0


class AuthPage(BasePage):
    def open(self, base_url: str) -> None:
        self.driver.get(base_url)
        self.wait.until(EC.visibility_of_element_located(self.by_testid("tab-login")))

    def register_client(
        self, *, name: str, email: str, password: str, accept_pdn: bool = True
    ) -> None:
        self.click("tab-register")
        self.fill("reg-name", name)
        self.fill("reg-email", email)
        self.fill("reg-password", password)
        pdn_box = self.wait.until(EC.element_to_be_clickable(self.by_testid("reg-pdn-consent")))
        if accept_pdn and not pdn_box.is_selected():
            pdn_box.click()
        self.click("reg-submit")

    def login(self, email: str, password: str) -> None:
        self.click("tab-login")
        self.fill("login-email", email)
        self.fill("login-password", password)
        self.click("login-submit")

    def submit_mfa(self, code: str) -> None:
        self.fill("mfa-code-input", code)
        self.click("mfa-submit")


class DashboardPage(BasePage):
    def wait_loaded(self) -> None:
        self.wait.until(EC.visibility_of_element_located(self.by_testid("user-badge-info")))

    def go_policy(self) -> None:
        self.click("nav-policy")
        self.wait.until(EC.visibility_of_element_located(self.by_testid("auth-policy-panel")))

    def go_qa(self) -> None:
        self.click("nav-qa")
        self.wait.until(EC.visibility_of_element_located(self.by_testid("qa-panel")))

    def go_security(self) -> None:
        self.click("nav-security")
        self.wait.until(EC.visibility_of_element_located(self.by_testid("security-panel")))

    def go_operations(self) -> None:
        self.click("nav-operations")
        self.wait.until(EC.visibility_of_element_located(self.by_testid("operations-panel")))

    def logout(self) -> None:
        self.click("logout-button")
        self.wait.until(EC.visibility_of_element_located(self.by_testid("tab-login")))
