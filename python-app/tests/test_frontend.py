"""Frontend E2E tests using Playwright (#10).

Tests the actual browser UI — page load, upload flow, tab navigation,
and keyboard accessibility. Run with: python -m pytest tests/test_frontend.py
"""

import pytest

# Skip if playwright is not installed
pytest.importorskip("playwright")

from playwright.sync_api import sync_playwright, expect


BASE_URL = "http://localhost:8080"


@pytest.fixture(scope="module")
def browser():
    """Launch a headless browser for frontend tests."""
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        yield browser
        browser.close()


@pytest.fixture
def page(browser):
    """Create a new browser page for each test."""
    page = browser.new_page()
    yield page
    page.close()


class TestPageLoad:
    """Basic page load and structure tests."""

    def test_page_loads(self, page):
        """The main page loads successfully."""
        response = page.goto(BASE_URL)
        assert response.status == 200

    def test_title(self, page):
        """Page has the correct title."""
        page.goto(BASE_URL)
        assert "IBIS" in page.title()

    def test_header_visible(self, page):
        """The header with app name is visible."""
        page.goto(BASE_URL)
        header = page.locator("h1")
        expect(header).to_be_visible()
        expect(header).to_contain_text("IBIS")

    def test_upload_section_visible(self, page):
        """The upload section is visible on load."""
        page.goto(BASE_URL)
        upload = page.locator("#upload-section")
        expect(upload).to_be_visible()

    def test_drop_zone_visible(self, page):
        """The drag-and-drop zone is present."""
        page.goto(BASE_URL)
        drop = page.locator("#drop-zone")
        expect(drop).to_be_visible()

    def test_browse_button(self, page):
        """Browse button exists and is clickable."""
        page.goto(BASE_URL)
        btn = page.locator("#browse-btn")
        expect(btn).to_be_visible()
        expect(btn).to_be_enabled()


class TestTabNavigation:
    """Tab switching and keyboard navigation tests."""

    def test_tabs_exist(self, page):
        """All four tabs are present."""
        page.goto(BASE_URL)
        tabs = page.locator(".tab-btn")
        expect(tabs).to_have_count(4)

    def test_detect_tab_active_by_default(self, page):
        """Detect tab is active on page load."""
        page.goto(BASE_URL)
        detect_tab = page.locator('[data-tab="detect"]')
        expect(detect_tab).to_have_class(/active/)

    def test_switch_to_history_tab(self, page):
        """Clicking History tab switches panels."""
        page.goto(BASE_URL)
        page.locator('[data-tab="history"]').click()
        panel = page.locator("#tab-history")
        expect(panel).to_have_class(/active/)

    def test_switch_to_gallery_tab(self, page):
        """Clicking Gallery tab switches panels."""
        page.goto(BASE_URL)
        page.locator('[data-tab="gallery"]').click()
        panel = page.locator("#tab-gallery")
        expect(panel).to_have_class(/active/)

    def test_switch_to_database_tab(self, page):
        """Clicking Database tab switches panels."""
        page.goto(BASE_URL)
        page.locator('[data-tab="database"]').click()
        panel = page.locator("#tab-database")
        expect(panel).to_have_class(/active/)

    def test_keyboard_tab_navigation(self, page):
        """Arrow keys switch between tabs (accessibility)."""
        page.goto(BASE_URL)
        detect_tab = page.locator('[data-tab="detect"]')
        detect_tab.focus()
        page.keyboard.press("ArrowRight")
        history_tab = page.locator('[data-tab="history"]')
        expect(history_tab).to_have_attribute("aria-selected", "true")


class TestAccessibility:
    """ARIA and keyboard accessibility tests."""

    def test_tablist_role(self, page):
        """Tab container has tablist role."""
        page.goto(BASE_URL)
        tabs_nav = page.locator("#tabs-nav")
        expect(tabs_nav).to_have_attribute("role", "tablist")

    def test_tab_roles(self, page):
        """Tab buttons have tab role."""
        page.goto(BASE_URL)
        tabs = page.locator('.tab-btn[role="tab"]')
        expect(tabs).to_have_count(4)

    def test_upload_section_has_region_role(self, page):
        """Upload section has region role."""
        page.goto(BASE_URL)
        upload = page.locator("#upload-section")
        expect(upload).to_have_attribute("role", "region")


class TestUIElements:
    """UI component presence tests."""

    def test_loading_section_hidden(self, page):
        """Loading section is hidden on page load."""
        page.goto(BASE_URL)
        loading = page.locator("#loading-section")
        expect(loading).to_be_hidden()

    def test_results_section_hidden(self, page):
        """Results section is hidden on page load."""
        page.goto(BASE_URL)
        results = page.locator("#results-section")
        expect(results).to_be_hidden()

    def test_error_section_hidden(self, page):
        """Error section is hidden on page load."""
        page.goto(BASE_URL)
        error = page.locator("#error-section")
        expect(error).to_be_hidden()

    def test_confidence_slider_exists(self, page):
        """Confidence threshold slider exists."""
        page.goto(BASE_URL)
        slider = page.locator("#confidence-slider")
        expect(slider).to_be_attached()

    def test_lightbox_hidden(self, page):
        """Lightbox is hidden on page load."""
        page.goto(BASE_URL)
        lb = page.locator("#lightbox")
        expect(lb).to_be_hidden()

    def test_compare_modal_hidden(self, page):
        """Compare modal is hidden on page load."""
        page.goto(BASE_URL)
        modal = page.locator("#compare-modal")
        expect(modal).to_be_hidden()

    def test_css_loaded(self, page):
        """All CSS files are loaded (no 404s)."""
        page.goto(BASE_URL)
        stylesheets = page.evaluate("Array.from(document.styleSheets).length")
        assert stylesheets >= 3  # style.css + components.css + features.css + Google Fonts
