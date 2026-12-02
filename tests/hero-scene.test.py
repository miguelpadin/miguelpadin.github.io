"""Browser checks against Astro: python3 tests/hero-scene.test.py."""

import os
import re
import unittest

from playwright.sync_api import expect, sync_playwright

SCENE_MODULE = re.compile(r"/(?:_astro/hero-scene\.[^/]+\.js|src/scripts/hero-scene\.ts)(?:\?.*)?$")


class HeroSceneTests(unittest.TestCase):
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
        self.errors = []
        self.page = self.context.new_page()
        self.page.on("pageerror", lambda error: self.errors.append(str(error)))
        # Observe actual GPU draws, not a production-only testing API.
        self.page.add_init_script("""window.heroDraws = 0;
          for (const name of ['drawElements', 'drawArrays']) {
            const original = WebGL2RenderingContext.prototype[name];
            WebGL2RenderingContext.prototype[name] = function(...args) {
              window.heroDraws++;
              return original.apply(this, args);
            };
          }""")

    def tearDown(self):
        self.context.close()

    def open(self, path="/"):
        self.page.goto(self.base_url + path, wait_until="networkidle")

    def assert_content(self):
        hero = self.page.locator("#hero-section")
        self.assertIn("Miguel", hero.inner_text())
        self.assertEqual(hero.get_by_role("link").count(), 5)
        self.assertEqual(hero.get_by_role("link", name="GitHub", exact=True)
                         .get_attribute("href"), "https://github.com/miguelpadin")
        self.assertFalse(self.page.evaluate(
            "document.documentElement.scrollWidth > innerWidth"))

    def assert_html_name(self):
        name = self.page.locator("hero-scene [data-hero-ink]")
        expect(name).to_be_visible()
        self.assertIn("PADÍN", name.inner_text().upper())
        self.assertEqual(name.evaluate("el => getComputedStyle(el).opacity"), "1")

    def pixels(self):
        return self.page.locator("hero-scene canvas").evaluate("""canvas =>
          new Promise(resolve => requestAnimationFrame(() => {
            const copy = document.createElement('canvas');
            copy.width = canvas.width; copy.height = canvas.height;
            const ctx = copy.getContext('2d');
            ctx.drawImage(canvas, 0, 0);
            const pixels = ctx.getImageData(0, 0, copy.width, copy.height).data;
            resolve(Array.from(pixels).filter((value, i) => i % 4 === 3 && value > 0).length);
          }))""")

    def test_scene_draws_type_and_reacts_to_pointer_and_scroll(self):
        self.open()
        canvas = self.page.locator("hero-scene canvas")
        expect(canvas).to_be_visible()
        self.page.wait_for_function("window.heroDraws > 0")
        self.assertEqual(canvas.get_attribute("aria-hidden"), "true")
        self.assertGreater(self.pixels(), 100)
        # The entrance settles; interaction wakes rendering up again.
        self.page.wait_for_timeout(2200)
        before = self.page.evaluate("window.heroDraws")
        name = self.page.locator("[data-hero-ink]").bounding_box()
        self.page.mouse.move(name["x"] + name["width"] * 0.3,
                             name["y"] + name["height"] * 0.5)
        self.page.wait_for_function("window.heroDraws > " + str(before))
        before = self.page.evaluate("window.heroDraws")
        self.page.evaluate("window.scrollTo(0, 200)")
        self.page.wait_for_function("window.heroDraws > " + str(before))
        self.assert_content()
        self.assertEqual(self.errors, [])

    def test_scene_stops_rendering_when_outside_the_viewport(self):
        self.open()
        expect(self.page.locator("hero-scene canvas")).to_be_visible()
        self.page.locator("#contact").scroll_into_view_if_needed()
        self.page.wait_for_timeout(250)
        before = self.page.evaluate("window.heroDraws")
        self.page.wait_for_timeout(250)
        self.assertEqual(self.page.evaluate("window.heroDraws"), before)
        self.page.evaluate("window.scrollTo(0, 0)")
        self.page.wait_for_function("window.heroDraws > " + str(before))

    def test_reduced_motion_uses_html_name_and_updates_live(self):
        self.page.emulate_media(reduced_motion="reduce")
        self.open()
        self.assert_html_name()
        self.assertEqual(self.page.locator("hero-scene canvas").count(), 0)
        self.assert_content()
        self.page.emulate_media(reduced_motion="no-preference")
        expect(self.page.locator("hero-scene canvas")).to_be_visible()
        self.page.emulate_media(reduced_motion="reduce")
        expect(self.page.locator("hero-scene canvas")).to_have_count(0)
        self.assert_html_name()
        self.assertEqual(self.errors, [])

    def test_webgl_failure_keeps_html_name_and_links_usable(self):
        self.page.add_init_script("""const original = HTMLCanvasElement.prototype.getContext;
          HTMLCanvasElement.prototype.getContext = function(type, ...args) {
            return type.startsWith('webgl') ? null : original.call(this, type, ...args);
          };""")
        self.open()
        self.assert_html_name()
        expect(self.page.locator("hero-scene canvas")).to_have_count(0)
        self.assert_content()
        self.assertEqual(self.errors, [])

    def test_context_loss_restores_html_name(self):
        self.open()
        canvas = self.page.locator("hero-scene canvas")
        expect(canvas).to_be_visible()
        canvas.evaluate("el => el.getContext('webgl2').getExtension('WEBGL_lose_context').loseContext()")
        expect(canvas).to_have_count(0)
        self.assert_html_name()
        self.assert_content()

    def test_locales_navigation_and_mobile_keep_one_scene_and_content(self):
        self.open()
        for path in ("/es/", "/gl/", "/"):
            self.page.locator(f'a[href="{path}"]').first.click()
            self.page.wait_for_url(self.base_url + path)
            expect(self.page.locator("hero-scene canvas")).to_have_count(1)
            self.assert_content()
        for width in (390, 320, 1280):
            self.page.set_viewport_size({"width": width, "height": 900})
            self.assert_content()
            expect(self.page.locator("hero-scene canvas")).to_be_visible()
        self.assertEqual(self.errors, [])

    def test_no_javascript_keeps_html_name_and_content(self):
        with self.browser.new_context(java_script_enabled=False) as context:
            page = context.new_page()
            page.route("**/*", lambda route: route.continue_()
                       if route.request.url.startswith(self.base_url + "/")
                       else route.abort())
            page.goto(self.base_url, wait_until="networkidle")
            name = page.locator("hero-scene [data-hero-ink]")
            expect(name).to_be_visible()
            self.assertIn("PADÍN", name.inner_text().upper())
            self.assertEqual(name.evaluate("el => getComputedStyle(el).opacity"), "1")
            self.assertEqual(page.locator("hero-scene canvas").count(), 0)
            self.assertIn("Miguel", page.locator("#hero-section").inner_text())

    def hold_scene_import(self):
        held = []
        blocked = True

        def intercept(route):
            if blocked:
                held.append(route)
            else:
                route.continue_()

        def release():
            nonlocal blocked
            blocked = False
            for route in held:
                route.continue_()

        self.context.route(SCENE_MODULE, intercept)
        self.page.goto(self.base_url, wait_until="domcontentloaded")
        for _ in range(50):
            if held:
                # The held import can delay `load` and astro:page-load.
                # Astro seeds history when the router module evaluates.
                self.page.wait_for_function(
                    "history.state && typeof history.state.index === 'number'")
                return release
            self.page.wait_for_timeout(100)
        self.fail("Deferred scene import was never requested")

    def test_motion_cycles_download_once_and_release_programs(self):
        self.page.add_init_script("""window.programBalance = 0;
          for (const name of ['createProgram', 'deleteProgram']) {
            const original = WebGL2RenderingContext.prototype[name];
            WebGL2RenderingContext.prototype[name] = function(...args) {
              window.programBalance += name === 'createProgram' ? 1 : -1;
              return original.apply(this, args);
            };
          }""")
        imports = []
        self.page.on("request", lambda request: imports.append(request.url)
                     if SCENE_MODULE.search(request.url) else None)
        self.page.emulate_media(reduced_motion="reduce")
        self.open()
        self.assertEqual(imports, [])
        for _ in range(2):
            self.page.emulate_media(reduced_motion="no-preference")
            self.page.wait_for_function("document.querySelector('hero-scene[data-ready] canvas')")
            self.page.emulate_media(reduced_motion="reduce")
            expect(self.page.locator("hero-scene canvas")).to_have_count(0)
            self.assertEqual(self.page.evaluate("programBalance"), 0)
        self.assertEqual(len(imports), 1)
        self.assertEqual(self.errors, [])

    def test_reduce_while_scene_import_is_pending(self):
        release = self.hold_scene_import()
        self.page.emulate_media(reduced_motion="reduce")
        release()
        self.page.wait_for_load_state("networkidle")
        self.assertEqual(self.page.evaluate("heroDraws"), 0)
        expect(self.page.locator("hero-scene canvas")).to_have_count(0)
        self.assert_html_name()
        self.page.emulate_media(reduced_motion="no-preference")
        self.page.wait_for_function("heroDraws > 0")
        self.assertEqual(self.errors, [])

    def test_navigation_while_scene_import_is_pending(self):
        release = self.hold_scene_import()
        self.page.evaluate("window.oldHost = document.querySelector('hero-scene')")
        self.page.locator('a[href="/es/"]').first.click()
        self.page.wait_for_url(self.base_url + "/es/")
        release()
        self.page.wait_for_function("heroDraws > 0")
        expect(self.page.locator("hero-scene canvas")).to_have_count(1)
        self.assertTrue(self.page.evaluate("!oldHost.isConnected && !oldHost.querySelector('canvas')"))
        self.assertEqual(self.errors, [])

    def test_rendered_response_and_disconnected_cleanup(self):
        self.open()
        self.page.wait_for_function("heroDraws > 0")
        self.page.wait_for_timeout(1600)
        host = self.page.locator("hero-scene")
        before = host.screenshot()
        name = self.page.locator("[data-hero-ink]").bounding_box()
        self.page.mouse.move(name["x"] + name["width"] * 0.4,
                             name["y"] + name["height"] * 0.5)
        self.page.wait_for_timeout(120)
        self.assertNotEqual(before, host.screenshot())
        self.page.evaluate("window.scrollTo(0, 240)")
        self.page.wait_for_timeout(800)
        expect(host).to_have_attribute("data-active", "")
        self.assertEqual(self.page.locator("[data-hero-ink]").evaluate(
            "el => getComputedStyle(el).opacity"), "0")
        self.page.evaluate("document.querySelector('hero-scene').remove()")
        draws = self.page.evaluate("heroDraws")
        self.page.mouse.move(800, 200)
        self.page.set_viewport_size({"width": 800, "height": 900})
        self.page.wait_for_timeout(400)
        self.assertEqual(self.page.evaluate("heroDraws"), draws)
        self.assertEqual(self.errors, [])

    def test_visibility_events_pause_and_resume_rendering(self):
        self.open()
        self.page.wait_for_function("heroDraws > 0")
        # Headless tabs stay visible. Exercise the browser event boundary
        # explicitly rather than claiming that opening another tab hides it.
        self.page.evaluate("""Object.defineProperty(document, 'hidden', {
          configurable: true, get: () => true
        }); document.dispatchEvent(new Event('visibilitychange'));""")
        draws = self.page.evaluate("heroDraws")
        self.page.mouse.move(1100, 120)
        self.page.set_viewport_size({"width": 1000, "height": 800})
        self.page.wait_for_timeout(200)
        self.assertEqual(self.page.evaluate("heroDraws"), draws)
        self.page.evaluate("""delete document.hidden;
          document.dispatchEvent(new Event('visibilitychange'));""")
        self.page.wait_for_function("heroDraws > " + str(draws))
        self.assertEqual(self.errors, [])

    def test_name_is_the_effect_surface_and_restores_html_at_rest(self):
        self.open()
        name = self.page.locator("hero-scene [data-hero-ink]")
        expect(name).to_contain_text("Miguel")
        self.assertIn("PADÍN", name.inner_text().upper())
        self.page.wait_for_function("document.querySelector('hero-scene[data-ready] canvas')")
        self.page.wait_for_function("!document.querySelector('hero-scene[data-active]')")
        self.assertEqual(name.evaluate("el => getComputedStyle(el).opacity"), "1")
        self.assertEqual(self.page.locator("hero-scene svg").count(), 0)
        self.assert_content()

    def test_pointer_refracts_cool_light_and_restores_the_plain_name(self):
        self.open()
        self.page.wait_for_function("document.querySelector('hero-scene[data-ready]')")
        self.page.wait_for_function("!document.querySelector('hero-scene[data-active]')")
        name = self.page.locator("[data-hero-ink]").bounding_box()
        self.page.mouse.move(name["x"] + name["width"] * 0.3,
                             name["y"] + name["height"] * 0.25)
        self.page.wait_for_timeout(60)
        # Refraction adds cool highlights that plain black/orange texture
        # displacement cannot produce. Read actual rendered GPU output.
        cool_pixels = self.page.locator("hero-scene canvas").evaluate("""canvas =>
          new Promise(resolve => requestAnimationFrame(() => {
            const copy = document.createElement('canvas');
            copy.width = canvas.width; copy.height = canvas.height;
            const ctx = copy.getContext('2d');
            ctx.drawImage(canvas, 0, 0);
            const pixels = ctx.getImageData(0, 0, copy.width, copy.height).data;
            let cool = 0;
            for (let i = 0; i < pixels.length; i += 4) {
              if (pixels[i + 3] > 180 &&
                  (pixels[i + 1] > pixels[i] + 15 || pixels[i + 2] > pixels[i] + 15)) cool++;
            }
            resolve(cool);
          }))""")
        self.assertGreater(cool_pixels, 10)
        self.page.mouse.move(0, 0)
        self.page.wait_for_function("!document.querySelector('hero-scene[data-active]')")
        self.assert_html_name()
        self.assertEqual(self.errors, [])

    def test_pointer_deforms_the_name_then_recovers_readable_text(self):
        self.open()
        name = self.page.locator("hero-scene [data-hero-ink]")
        expect(name).to_be_visible()
        self.page.wait_for_function("document.querySelector('hero-scene[data-ready]')")
        self.page.wait_for_function("!document.querySelector('hero-scene[data-active]')")
        host = self.page.locator("hero-scene")
        before = host.screenshot()
        bounds = name.bounding_box()
        self.page.mouse.move(bounds["x"] + bounds["width"] * 0.3,
                             bounds["y"] + bounds["height"] * 0.5)
        expect(host).to_have_attribute("data-active", "")
        self.page.wait_for_timeout(120)
        self.assertNotEqual(before, host.screenshot())
        self.page.mouse.move(0, 0)
        self.page.wait_for_function("!document.querySelector('hero-scene[data-active]')")
        self.assertEqual(name.evaluate("el => getComputedStyle(el).opacity"), "1")
        self.assertEqual(self.errors, [])

    def test_scroll_fragments_name_without_hiding_biography(self):
        self.open()
        name = self.page.locator("hero-scene [data-hero-ink]")
        expect(name).to_be_visible()
        self.page.wait_for_function("document.querySelector('hero-scene[data-ready]')")
        self.page.wait_for_function("!document.querySelector('hero-scene[data-active]')")
        before = self.page.locator("hero-scene").screenshot()
        self.page.evaluate("window.scrollTo(0, 190)")
        expect(self.page.locator("hero-scene")).to_have_attribute("data-active", "")
        self.page.wait_for_timeout(250)
        self.assertNotEqual(before, self.page.locator("hero-scene").screenshot())
        self.assert_content()
        self.page.evaluate("window.scrollTo(0, 0)")
        self.page.wait_for_function("!document.querySelector('hero-scene[data-active]')")
        self.assertEqual(name.evaluate("el => getComputedStyle(el).opacity"), "1")

    def install_native_gpu_probe(self):
        self.page.add_init_script("""window.gpu = {uploads: 0, faults: 0};
          for (const kind of ['Shader', 'Program', 'Texture']) {
            gpu[kind] = new Set();
            const p = WebGL2RenderingContext.prototype;
            const create = p['create' + kind], remove = p['delete' + kind];
            p['create' + kind] = function(...args) {
              const object = create.apply(this, args);
              if (object) gpu[kind].add(object);
              return object;
            };
            p['delete' + kind] = function(object) {
              gpu[kind].delete(object);
              return remove.call(this, object);
            };
          }
          const p = WebGL2RenderingContext.prototype;
          const source = p.shaderSource, upload = p.texImage2D;
          p.shaderSource = function(shader, text) {
            if (this.getShaderParameter(shader, this.SHADER_TYPE) === this.FRAGMENT_SHADER) {
              if (location.hash === '#compile') {
                gpu.faults++; text += '\\ninvalid shader;';
              }
              if (location.hash === '#link') {
                gpu.faults++;
                text = text.replace('in vec2 v_uv;', 'in vec3 v_uv;')
                  .replace('vec2(v_uv.x, 1.0 - v_uv.y)',
                           'vec2(v_uv.x + v_uv.z, 1.0 - v_uv.y)');
              }
            }
            return source.call(this, shader, text);
          };
          p.texImage2D = function(...args) {
            gpu.uploads++;
            if (location.hash === '#upload') {
              gpu.faults++;
              throw new DOMException('Probe upload failure', 'InvalidStateError');
            }
            return upload.apply(this, args);
          };
          window.gpuBalances = () =>
            ['Shader', 'Program', 'Texture'].map(kind => gpu[kind].size);""")

    def test_native_gpu_initial_failures_preserve_html(self):
        self.install_native_gpu_probe()
        for fault in ("compile", "link", "upload"):
            with self.subTest(fault=fault):
                # Each fault needs a fresh document, not a hash-only navigation.
                self.page.goto("about:blank")
                self.open("/#" + fault)
                self.page.wait_for_function("gpu.faults > 0")
                self.assert_html_name()
                expect(self.page.locator("hero-scene canvas")).to_have_count(0)
                self.assertEqual(self.page.evaluate("gpuBalances()"), [0, 0, 0])
                self.assert_content()
        self.assertEqual(self.errors, [])

    def test_native_gpu_objects_balance_across_motion_and_navigation(self):
        self.install_native_gpu_probe()
        self.open()
        for path in ("/es/", "/gl/", "/", "/es/"):
            self.page.wait_for_function("document.querySelector('hero-scene[data-ready]')")
            self.page.emulate_media(reduced_motion="reduce")
            expect(self.page.locator("hero-scene canvas")).to_have_count(0)
            self.assertEqual(self.page.evaluate("gpuBalances()"), [0, 0, 0])
            self.assert_html_name()
            self.page.emulate_media(reduced_motion="no-preference")
            self.page.wait_for_function("document.querySelector('hero-scene[data-ready]')")
            self.page.locator(f'a[href="{path}"]').first.click()
            self.page.wait_for_url(self.base_url + path)
            self.page.wait_for_function("document.querySelector('hero-scene[data-ready]')")
            self.assertEqual(self.page.evaluate("gpuBalances()"), [0, 1, 1])
        self.assertEqual(self.errors, [])

    def test_font_event_rerasterizes_after_responsive_resize(self):
        self.install_native_gpu_probe()
        self.open()
        self.page.wait_for_function("document.querySelector('hero-scene[data-ready]')")
        for width in (320, 390, 1280):
            before = self.page.evaluate("gpu.uploads")
            self.page.set_viewport_size({"width": width, "height": 900})
            self.page.wait_for_function(f"gpu.uploads > {before}")
            before = self.page.evaluate("gpu.uploads")
            self.page.evaluate("""() => {
              document.querySelector('[data-hero-ink]').style.fontFamily = 'Georgia, serif';
              document.fonts.dispatchEvent(new Event('loadingdone'));
            }""")
            self.page.wait_for_function(f"gpu.uploads > {before}")
            self.assertGreater(self.pixels(), 100)
            self.assert_content()
        self.assertEqual(self.errors, [])


if __name__ == "__main__":
    unittest.main()
