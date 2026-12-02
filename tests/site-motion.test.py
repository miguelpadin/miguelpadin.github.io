"""Page-level motion checks: python3 tests/site-motion.test.py."""

import os
import unittest

from playwright.sync_api import expect, sync_playwright


class SiteMotionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.playwright = sync_playwright().start()
        cls.browser = cls.playwright.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.playwright.stop()

    def setUp(self):
        self.base_url = os.environ.get("SKILLS_BASE_URL", "http://127.0.0.1:4329")
        self.context = self.browser.new_context(viewport={"width": 1280, "height": 900})
        self.context.route("**/*", lambda route: route.continue_()
                           if route.request.url.startswith(self.base_url + "/")
                           else route.abort())
        self.page = self.context.new_page()
        self.errors = []
        self.page.on("pageerror", lambda error: self.errors.append(str(error)))

    def tearDown(self):
        self.context.close()

    def open(self, path="/"):
        self.page.goto(self.base_url + path, wait_until="networkidle")

    def assert_no_overflow(self):
        self.assertFalse(self.page.evaluate("document.documentElement.scrollWidth > innerWidth"))
        self.assertEqual(self.errors, [])

    def test_hero_has_no_new_background_but_keeps_ink_and_links(self):
        self.open()
        self.assertEqual(self.page.locator("#hero-section motion-surface").count(), 0)
        expect(self.page.locator("hero-scene canvas")).to_have_count(1)
        self.assertEqual(self.page.locator("#hero-section").get_by_role("link").count(), 5)
        self.assert_no_overflow()

    def test_contact_has_no_background_rings_but_keeps_foreground_effects(self):
        self.open()
        decoration = self.page.locator("#contact motion-surface")
        self.assertEqual(decoration.evaluate("el => getComputedStyle(el, '::before').content"), "none")
        self.assertEqual(self.page.locator("#contact .contact-outline").count(), 1)
        self.assertEqual(self.page.locator("#contact").get_by_role("link").count(), 3)
        self.assert_no_overflow()

    def test_experience_trace_follows_scroll_without_changing_content(self):
        self.open()
        track = self.page.locator(".experience-track")
        expect(track).to_be_attached()
        text = track.inner_text()
        track.evaluate("el => scrollTo(0, el.getBoundingClientRect().top + scrollY - innerHeight * 0.8)")
        self.page.wait_for_timeout(150)
        before = self.page.locator("#experience").evaluate(
            "el => parseFloat(el.style.getPropertyValue('--timeline-progress'))")
        self.page.evaluate("window.scrollBy(0, 600)")
        self.page.wait_for_function("""before => parseFloat(document.querySelector('#experience')
          .style.getPropertyValue('--timeline-progress')) > before + 0.01""", arg=before)
        self.assertEqual(track.inner_text(), text)
        self.assert_no_overflow()

    def test_skill_focus_tracks_pointer_and_keyboard_without_moving_links(self):
        self.open()
        vue = self.page.locator("#skills").get_by_role("link", name="Vue", exact=True)
        vue.scroll_into_view_if_needed()
        self.page.wait_for_timeout(500)
        before = vue.bounding_box()
        vue.hover()
        group = self.page.locator("#skills .skill-group").filter(
            has=self.page.get_by_role("link", name="Vue", exact=True))
        expect(group).to_have_attribute("data-lit", "")
        self.assertEqual(vue.bounding_box(), before)
        antigravity = self.page.locator("#skills").get_by_role("link", name="Antigravity", exact=True)
        antigravity.focus()
        ai = self.page.locator("#skills .skill-group").filter(
            has=self.page.get_by_role("link", name="Antigravity", exact=True))
        expect(ai).to_have_attribute("data-lit", "")
        expect(group).not_to_have_attribute("data-lit", "")
        self.assertEqual(antigravity.get_attribute("href"), "https://antigravity.google/")
        self.assert_no_overflow()

    def test_contact_fills_the_outline_and_moves_labels_not_hit_targets(self):
        self.open()
        contact = self.page.locator("#contact")
        self.assertEqual(contact.locator(".contact-outline").count(), 1)
        contact.scroll_into_view_if_needed()
        self.page.wait_for_function("parseFloat(document.querySelector('#contact').style.getPropertyValue('--contact-fill')) > 0")
        self.page.wait_for_function("getComputedStyle(document.querySelector('#contact .contact-block')).transform === 'none'")
        email = contact.get_by_role("link", name="miguel.padin.dominguez@gmail.com")
        before = email.bounding_box()
        email.hover(position={"x": 80, "y": 20})
        label = email.locator("span")
        self.page.wait_for_function("el => getComputedStyle(el).transform !== 'none'", arg=label.element_handle())
        self.assertEqual(email.bounding_box(), before)
        self.assertEqual(email.get_attribute("href"), "mailto:miguel.padin.dominguez@gmail.com")
        email.focus()
        self.page.wait_for_timeout(250)
        self.assertEqual(email.locator(".contact-arrow").evaluate("el => getComputedStyle(el).opacity"), "1")
        self.assert_no_overflow()

    def test_reduced_motion_disables_new_effects_and_keeps_mobile_content(self):
        self.page.emulate_media(reduced_motion="reduce")
        self.open()
        expect(self.page.locator("motion-surface")).to_have_count(3)
        expect(self.page.locator("motion-surface canvas")).to_have_count(0)
        expect(self.page.locator("section[data-motion]")).to_have_count(0)
        self.page.emulate_media(reduced_motion="no-preference")
        expect(self.page.locator("section[data-motion]")).to_have_count(3)
        self.page.emulate_media(reduced_motion="reduce")
        expect(self.page.locator("motion-surface canvas")).to_have_count(0)
        expect(self.page.locator("section[data-motion]")).to_have_count(0)
        for width in (320, 390):
            self.page.set_viewport_size({"width": width, "height": 844})
            self.page.locator("#contact").scroll_into_view_if_needed()
            self.assertEqual(self.page.locator("#contact").get_by_role("link").count(), 3)
            self.assert_no_overflow()

    def test_client_navigation_replaces_motion_surfaces_without_stale_state(self):
        self.open()
        expect(self.page.locator("section[data-motion]")).to_have_count(3)
        self.page.evaluate("""window.oldSurfaces = [...document.querySelectorAll('motion-surface')];
          window.oldSections = [...document.querySelectorAll('section[data-motion]')];""")
        self.page.locator('a[href="/es/"]').first.click()
        self.page.wait_for_url(self.base_url + "/es/")
        expect(self.page.locator("motion-surface")).to_have_count(3)
        expect(self.page.locator("section[data-motion]")).to_have_count(3)
        self.assertTrue(self.page.evaluate("oldSurfaces.every(el => !el.isConnected)"))
        self.assertTrue(self.page.evaluate("oldSections.every(el => !el.hasAttribute('data-motion'))"))
        self.assert_no_overflow()


if __name__ == "__main__":
    unittest.main()
