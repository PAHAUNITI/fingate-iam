from __future__ import annotations

import pathlib
import socket
import threading
import time
from collections.abc import Iterator

import allure
import pytest
import uvicorn
from pyotp.totp import TOTP
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.edge.options import Options as EdgeOptions
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.main import create_app
from tests.e2e.pages import AuthPage, DashboardPage
from tests.integration.test_auth_flows import STRONG_PW

SCREENSHOT_DIR = pathlib.Path(__file__).resolve().parents[2] / "reports" / "screenshots"


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _build_edge_driver() -> webdriver.Edge:
    options = EdgeOptions()
    options.add_argument("--headless=new")
    options.add_argument("--window-size=1440,900")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    return webdriver.Edge(options=options)


@pytest.fixture
def live_server_url(
    test_settings: Settings,
    clean_db: async_sessionmaker[AsyncSession],
) -> Iterator[str]:
    _ = clean_db
    port = _free_port()
    live_settings = Settings(
        APP_ENV="test",
        APP_HOST="127.0.0.1",
        APP_PORT=port,
        APP_BASE_URL=f"http://127.0.0.1:{port}",
        DATABASE_URL=test_settings.DATABASE_URL,
        TEST_DATABASE_URL=test_settings.TEST_DATABASE_URL,
        MIGRATION_DATABASE_URL=test_settings.MIGRATION_DATABASE_URL,
        JWT_SECRET_KEY=test_settings.JWT_SECRET_KEY,
        COOKIE_SECURE=False,
        COOKIE_SAMESITE="strict",
    )
    app = create_app(settings=live_settings)
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    deadline = time.monotonic() + 15.0
    while not server.started and time.monotonic() < deadline:
        time.sleep(0.1)
    if not server.started:
        raise RuntimeError("Live Uvicorn server failed to start for E2E test")

    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=5.0)


@pytest.fixture
def edge_driver() -> Iterator[webdriver.Edge]:
    driver = _build_edge_driver()
    try:
        yield driver
    finally:
        driver.quit()


def _attach_screenshot(driver: webdriver.Edge, name: str) -> None:
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    path = SCREENSHOT_DIR / f"{name}.png"
    driver.save_screenshot(str(path))
    allure.attach.file(str(path), name=name, attachment_type=allure.attachment_type.PNG)


@pytest.mark.e2e
@allure.feature("E2E UI / Selenium (Edge)")
class TestE2EAuthUI:
    @allure.id("TC-AUTH-001")
    @allure.id("TC-AUTH-004")
    @allure.id("TC-AUTH-007")
    def test_register_152fz_login_and_zero_localstorage_tokens(
        self, live_server_url: str, edge_driver: webdriver.Edge
    ) -> None:
        auth = AuthPage(edge_driver)
        dash = DashboardPage(edge_driver)
        auth.open(live_server_url)

        # Marketing checkbox must NOT be pre-selected
        auth.click("tab-register")
        mkt = edge_driver.find_element(By.CSS_SELECTOR, '[data-testid="reg-marketing-consent"]')
        pdn = edge_driver.find_element(By.CSS_SELECTOR, '[data-testid="reg-pdn-consent"]')
        assert not mkt.is_selected()
        assert not pdn.is_selected()

        # Without 152-FZ consent -> error shown
        auth.register_client(
            name="Селениум Тест", email="e2e1@fingate.ru", password=STRONG_PW, accept_pdn=False
        )
        assert "152-ФЗ" in auth.text_of("auth-error")

        # Complete registration and login
        auth.register_client(
            name="Селениум Тест", email="e2e1@fingate.ru", password=STRONG_PW, accept_pdn=True
        )
        assert "Аккаунт создан" in auth.text_of("auth-info")
        auth.login("e2e1@fingate.ru", STRONG_PW)
        dash.wait_loaded()
        assert "Client" in dash.text_of("user-badge-info")

        # Verify devsecops-guardian storage invariant: zero tokens in localStorage/sessionStorage
        storage_len = edge_driver.execute_script(
            "return window.localStorage.length + window.sessionStorage.length;"
        )
        assert storage_len == 0
        # HttpOnly cookies are invisible to document.cookie; only fg_csrf is readable
        doc_cookies = str(edge_driver.execute_script("return document.cookie;"))
        assert "fg_csrf=" in doc_cookies
        assert "fg_access=" not in doc_cookies
        assert "fg_refresh=" not in doc_cookies
        _attach_screenshot(edge_driver, "e2e_dashboard_client")

    @allure.id("TC-AUTH-011")
    def test_bruteforce_lockout_banner_in_ui(
        self, live_server_url: str, edge_driver: webdriver.Edge
    ) -> None:
        auth = AuthPage(edge_driver)
        auth.open(live_server_url)
        auth.register_client(name="Блок Юзер", email="e2elock@fingate.ru", password=STRONG_PW)
        auth.wait.until(EC.visibility_of_element_located(auth.by_testid("auth-info")))

        for attempt in range(5):
            auth.fill("login-email", "e2elock@fingate.ru")
            auth.fill("login-password", f"WrongPass{attempt}!")
            auth.click("login-submit")
            if attempt < 4:
                auth.wait.until(EC.visibility_of_element_located(auth.by_testid("auth-error")))

        banner = auth.text_of("lockout-banner")
        assert "423 Locked" in banner
        _attach_screenshot(edge_driver, "e2e_lockout_423")

    @allure.id("TC-AUTH-017")
    def test_mfa_totp_enrollment_and_login_flow(
        self, live_server_url: str, edge_driver: webdriver.Edge
    ) -> None:
        auth = AuthPage(edge_driver)
        dash = DashboardPage(edge_driver)
        auth.open(live_server_url)
        auth.register_client(name="МФА Юзер", email="e2emfa@fingate.ru", password=STRONG_PW)
        auth.wait.until(EC.visibility_of_element_located(auth.by_testid("auth-info")))
        auth.login("e2emfa@fingate.ru", STRONG_PW)
        dash.wait_loaded()

        dash.go_security()
        dash.click("mfa-start-setup")
        secret = dash.text_of("mfa-secret-value").strip()
        _attach_screenshot(edge_driver, "e2e_mfa_qr_setup")

        dash.fill("mfa-confirm-input", TOTP(secret).now())
        dash.click("mfa-confirm-submit")
        dash.wait.until(EC.visibility_of_element_located(dash.by_testid("recovery-codes-box")))

        dash.logout()
        auth.login("e2emfa@fingate.ru", STRONG_PW)
        auth.submit_mfa(TOTP(secret).now())
        dash.wait_loaded()
        assert "МФА Юзер" in dash.text_of("user-badge-info")

    @allure.id("TC-AUTH-015")
    def test_multi_session_revoke_evicts_second_browser(
        self, live_server_url: str, edge_driver: webdriver.Edge
    ) -> None:
        driver2 = _build_edge_driver()
        try:
            auth1 = AuthPage(edge_driver)
            dash1 = DashboardPage(edge_driver)
            auth1.open(live_server_url)
            auth1.register_client(
                name="Мульти Сессия", email="multiui@fingate.ru", password=STRONG_PW
            )
            auth1.wait.until(EC.visibility_of_element_located(auth1.by_testid("auth-info")))
            auth1.login("multiui@fingate.ru", STRONG_PW)
            dash1.wait_loaded()

            # Second independent browser logs into same account
            auth2 = AuthPage(driver2)
            dash2 = DashboardPage(driver2)
            auth2.open(live_server_url)
            auth2.login("multiui@fingate.ru", STRONG_PW)
            dash2.wait_loaded()

            # Browser 1 lists sessions and revokes Browser 2
            dash1.go_security()
            WebDriverWait(edge_driver, 10).until(
                lambda d: (
                    len(d.find_elements(By.CSS_SELECTOR, '[data-testid^="session-row-"]')) == 2
                )
            )
            revoke_buttons = edge_driver.find_elements(
                By.CSS_SELECTOR, '[data-testid^="revoke-session-"]'
            )
            assert len(revoke_buttons) == 1
            revoke_buttons[0].click()
            WebDriverWait(edge_driver, 10).until(
                lambda d: (
                    len(d.find_elements(By.CSS_SELECTOR, '[data-testid^="session-row-"]')) == 1
                )
            )

            # Browser 2 reloads -> instantly evicted to login view
            driver2.refresh()
            auth2.wait.until(EC.visibility_of_element_located(auth2.by_testid("tab-login")))
        finally:
            driver2.quit()

    @allure.id("TC-AUTH-018")
    @allure.id("TC-AUTH-020")
    def test_rbac_visibility_step_up_modal_and_mobile_viewport(
        self,
        live_server_url: str,
        edge_driver: webdriver.Edge,
        admin_session_factory: async_sessionmaker[AsyncSession],
    ) -> None:
        _ = admin_session_factory
        auth = AuthPage(edge_driver)
        dash = DashboardPage(edge_driver)
        auth.open(live_server_url)
        auth.register_client(name="СтепАп Клиент", email="stepup@fingate.ru", password=STRONG_PW)
        auth.wait.until(EC.visibility_of_element_located(auth.by_testid("auth-info")))
        auth.login("stepup@fingate.ru", STRONG_PW)
        dash.wait_loaded()

        # Client lands on Auth Policy & RBAC Matrix first (Topic 2 core), cannot see Admin/Audit
        dash.go_security()
        assert dash.is_present("subtab-audit") is False
        assert dash.is_present("subtab-admin") is False
        dash.go_policy()
        dash.wait.until(EC.visibility_of_element_located(dash.by_testid("rbac-matrix-table")))
        _attach_screenshot(edge_driver, "e2e_auth_policy")

        # Navigate to QA Workbench tab and run interactive policy evaluation
        dash.go_qa()
        dash.wait.until(EC.visibility_of_element_located(dash.by_testid("qa-scenarios-grid")))
        dash.fill("qa-sim-password-input", "Password1!")
        dash.click("qa-eval-submit")
        dash.wait.until(EC.visibility_of_element_located(dash.by_testid("qa-eval-result")))
        assert "COMMON_WEAK_PASSWORD" in dash.text_of("qa-eval-result")
        _attach_screenshot(edge_driver, "e2e_qa_workbench")

        # Navigate to Bank / Crypto demo tab and trigger BANK Step-Up Modal on amount >= 50000
        dash.go_operations()
        dash.fill("op-amount", "60000.00")
        dash.click("op-submit")
        dash.wait.until(EC.visibility_of_element_located(dash.by_testid("step-up-modal")))
        _attach_screenshot(edge_driver, "e2e_step_up_modal")
        dash.fill("step-up-password-input", STRONG_PW)
        dash.click("step-up-confirm")
        dash.wait.until(EC.invisibility_of_element_located(dash.by_testid("step-up-modal")))
        WebDriverWait(edge_driver, 10).until(
            lambda d: "60000.00 RUB" in dash.text_of("operations-table")
        )
        assert "Ждёт роль Compliance" in dash.text_of("operations-table")

        # Switch to CRYPTO rail (USDT Step-Up >= 500) and verify wallet transfer
        dash.click("rail-crypto")
        dash.fill("op-amount", "500.00")
        dash.click("op-submit")
        dash.wait.until(EC.visibility_of_element_located(dash.by_testid("step-up-modal")))
        dash.fill("step-up-password-input", STRONG_PW)
        dash.click("step-up-confirm")
        dash.wait.until(EC.invisibility_of_element_located(dash.by_testid("step-up-modal")))
        WebDriverWait(edge_driver, 10).until(
            lambda d: "500.00 USDT" in dash.text_of("operations-table")
        )
        _attach_screenshot(edge_driver, "e2e_bank_crypto_demo")

        # Verify mobile viewport 390x844 has no horizontal overflow
        edge_driver.set_window_size(390, 844)
        time.sleep(0.3)
        overflow = edge_driver.execute_script(
            "return document.documentElement.scrollWidth > window.innerWidth;"
        )
        assert overflow is False
        _attach_screenshot(edge_driver, "e2e_mobile_390")

        # Quick-switch role via header Demo Switcher to Compliance and approve AML transfer
        edge_driver.set_window_size(1440, 900)
        Select(
            edge_driver.find_element(By.CSS_SELECTOR, '[data-testid="demo-role-switcher"]')
        ).select_by_value("Compliance")
        WebDriverWait(edge_driver, 10).until(
            lambda _d: "Compliance" in dash.text_of("user-badge-info")
        )
        WebDriverWait(edge_driver, 10).until(
            lambda d: len(d.find_elements(By.CSS_SELECTOR, '[data-testid^="approve-op-"]')) >= 1
        )
        edge_driver.find_elements(By.CSS_SELECTOR, '[data-testid^="approve-op-"]')[0].click()
        WebDriverWait(edge_driver, 10).until(
            lambda _d: "ОДОБРЕНА" in dash.text_of("operations-table")
        )
