"""Record an interactive walkthrough of the offline lab with Playwright and FFmpeg.

    python -m pip install playwright
    python -m playwright install chromium
    python build_lab.py
    python record_demo.py --output ../AgentLab-EP02.mp4

Requires ffmpeg with libx264 on PATH. Use --browser /path/to/chrome when
Chromium is already installed. Add --check to run the UI tests without encoding.
The browser reads only the local HTML and its embedded fonts and results.
"""
from argparse import ArgumentParser
import json
from pathlib import Path
import subprocess
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
FPS = 15
DURATION = {'#inspect': 1.6, '#rotate': .75}


def check(page, report):
    """Exercise the UI without recording a video."""
    for width in (360, 390, 720):
        page.set_viewport_size({'width': width, 'height': 900})
        for view in ('Cases', 'Guard', 'Results', 'Retest', 'Costs'):
            page.locator('#tab' + view).click()
            assert page.locator('#' + view.lower()).is_visible()
            assert page.evaluate('document.body.scrollWidth <= innerWidth')
        page.locator('#reset').click()
    page.locator('#tabCases').click()
    page.locator('#kind').select_option('All cases')
    assert page.locator('#caseChoice option').count() == len(report['rows'])
    for r in report['rows']:
        page.locator('#caseChoice').select_option(r['id'])
        assert page.locator('#question').text_content() == r['prompt'].splitlines()[2][10:]
    page.locator('#prompt').click()
    assert page.locator('#detail pre').text_content() == report['rows'][-1]['prompt']
    page.locator('#dismiss').click()
    page.locator('#tabGuard').click()
    for mode, count in [('weak', 'found'), ('strict', 'bound')]:
        page.locator('#' + mode).click()
        ev = report['local']['evidence']
        wrong, kept = ev['wrong' + count.capitalize()], ev[count]
        assert page.locator('#errorCount strong').text_content() == f'{wrong} / {kept}'
    page.locator('#reset').click()
    page.locator('#tabRetest').click()
    rot = report['rotation']
    if rot.get('firstId'):
        assert page.locator('#retCase').input_value() == rot['firstId']
        for side in ('firstBefore', 'firstAfter'):
            assert rot[side] in page.locator('#picked').text_content()
            page.locator('#rotate').click()
    page.locator('#tabCosts').click()
    for i, side in enumerate(('local', 'cloud')):
        m = report[side]
        amount = [20, 100][i] + 2*m['wrong'] + m['review']
        assert page.locator('#bars b').nth(i).text_content() == f'${amount:,.2f}'
    page.locator('#edit').click()
    page.locator('#baselocal').fill('0')
    page.locator('#basecloud').fill('0')
    page.locator('#apply').click()
    for name in ('penalty', 'review'):
        page.locator('#' + name).press('Home')
    assert 'Equal costs' in page.locator('#breakEven').text_content()
    page.locator('#reset').click()
    page.locator('#method').click()
    assert 'Evidence checks' in page.locator('#detailBody').text_content()
    page.locator('#dismiss').click()
    print('Verified navigation, case prompts, guard, retest, arithmetic, reset and tie handling.')


class Recorder:
    """Use real pointer events. Sample browser animations on a fixed timeline.

    Only changing frames need fresh captures. Holds reuse the final JPEG until
    the next action. FFmpeg exports the 15 fps capture as a silent 30 fps MP4.
    """
    def __init__(self, page, pipe):
        self.page = page
        self.pipe = pipe
        self.point = (682, 811)
        self.frames = 0
        self.mouse = page.mouse

    def frame(self, repeats=1):
        image = self.page.screenshot(type='jpeg', quality=96, scale='device')
        for _ in range(repeats):
            self.pipe.write(image)
        self.frames += repeats

    def hold(self, seconds):
        self.page.evaluate('document.getAnimations().forEach(a => a.finish())')
        if self.page.evaluate('document.querySelector("footer").getBoundingClientRect().bottom > innerHeight'):
            raise RuntimeError('Dashboard clipped. Check the 720 × 900 layout.')
        self.frame(round(seconds * FPS))

    def animate(self, seconds):
        self.page.evaluate('''() => {
            window.clips = document.getAnimations()
            for (const a of clips) { a.pause(); a.currentTime = 0 }
        }''')
        for i in range(round(FPS * seconds)):
            self.page.evaluate('t => clips.forEach(a => a.currentTime = t)', (i+1)*1000/FPS)
            self.frame()
        self.page.evaluate('clips.forEach(a => a.finish())')

    def center(self, selector, fraction=.5):
        box = self.page.locator(selector).bounding_box()
        return box['x'] + box['width']*fraction, box['y'] + box['height']/2

    def glide(self, end, seconds=.6):
        steps = round(seconds*FPS)
        for i in range(steps):
            t = (i+1)/steps
            k = t*t*(3-2*t)
            self.mouse.move(*(a+(b-a)*k for a, b in zip(self.point, end)))
            self.frame()
        self.point = end

    def click(self, selector):
        self.glide(self.center(selector, .9 if selector in ('#audit', '#inspect', '#testOrder', '#price') else .82))
        self.mouse.down()
        self.frame()
        self.mouse.up()
        self.animate(DURATION.get(selector, .4))

    def drag(self, selector, target, seconds):
        control = self.page.locator(selector)
        box = control.bounding_box()
        lo, hi, current, step = control.evaluate('e => [+e.min, +e.max, +e.value, +e.step]')

        def handle(value):
            # CSS thumb width is 26 pixels at the recording viewport.
            return (box['x']+13+(box['width']-26)*(value-lo)/(hi-lo), box['y']+box['height']/2)

        self.glide(handle(current), .6)
        self.mouse.down()
        self.frame()
        self.glide(handle(target), seconds)
        self.mouse.up()
        # One pixel may span several discrete values on a range input.
        value = float(control.input_value())
        for _ in range(round(abs(value-target)/step)):
            control.press('ArrowLeft' if value > target else 'ArrowRight')
        assert abs(float(control.input_value())-target) < .00001
        self.glide((566, self.point[1]+16), .36)

    def demo(self):
        self.hold(3.5)
        self.glide(self.center('#policy mark', .93))
        self.hold(.75)
        self.click('#audit')
        self.hold(3)
        self.click('#strict')
        self.hold(3.35)
        self.click('#inspect')
        self.hold(3.6)
        self.click('#testOrder')
        self.hold(2.6)
        self.click('#rotate')
        self.hold(3.35)
        self.click('#price')
        self.hold(2.2)
        self.drag('#vol', 50, .55)
        self.hold(2.35)
        self.drag('#vol', 1000, 1.7)
        self.hold(2.4)
        self.drag('#penalty', 0, 1.05)
        self.hold(1.85)
        self.drag('#penalty', 2, .8)
        self.hold(2.2)
        print(f'Captured {self.frames/FPS:.1f}s.')


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--browser', type=Path)
    parser.add_argument('--html', type=Path, default=HERE/'lab.html')
    parser.add_argument('--output', type=Path, default=HERE.parent/'AgentLab-EP02.mp4')
    parser.add_argument('--check', action='store_true')
    opts = parser.parse_args()
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=opts.browser.resolve() if opts.browser else None)
        page = browser.new_page(viewport={'width': 720, 'height': 900}, device_scale_factor=1.5,
                                offline=True, reduced_motion='reduce' if opts.check else 'no-preference')
        errors = []
        page.on('pageerror', lambda exc: errors.append(str(exc)))
        url = opts.html.resolve().as_uri()
        page.goto(url if opts.check else url+'?film')
        page.evaluate('document.fonts.ready')
        report = json.loads(page.locator('#data').text_content())
        if opts.check:
            check(page, report)
        else:
            if not page.locator('#policy mark').is_visible():
                raise RuntimeError('This walkthrough requires the original TP-005 parking example.')
            cover = opts.output.with_name(opts.output.stem+'-Cover.png')
            page.evaluate('document.getAnimations().forEach(a=>a.finish())')
            page.mouse.move(-80, -80)
            page.screenshot(path=cover)
            cmd = ['ffmpeg', '-loglevel', 'error', '-y', '-f', 'image2pipe', '-framerate', str(FPS),
                   '-vcodec', 'mjpeg', '-i', '-', '-an', '-vf', 'fps=30,scale=out_color_matrix=bt709:out_range=tv',
                   '-c:v', 'libx264', '-preset', 'veryfast', '-threads', '4', '-crf', '16',
                   '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709',
                   '-color_trc', 'bt709', '-movflags', '+faststart', str(opts.output)]
            with subprocess.Popen(cmd, stdin=subprocess.PIPE) as writer:
                Recorder(page, writer.stdin).demo()
            if writer.returncode:
                raise RuntimeError('Video encoding failed')
            print(cover, opts.output)
        browser.close()
        if errors:
            raise RuntimeError(errors)


if __name__ == '__main__':
    main()
