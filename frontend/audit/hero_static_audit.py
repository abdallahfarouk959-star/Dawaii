import argparse
import hashlib
import json
import os
import pathlib
import re
import tempfile
import time

from browser_audit import chrome_driver


BASELINES = {
    'frontend/src/pages/LandingPage.tsx': '68a4bc2986f4a863df51d5b3b22bcdf66f9baa2d3735e88e30b38e5c801adb5a',
    'frontend/src/components/ChatWidget.tsx': '18ac48d9ad39acf7c026463eeecc69e9bba41599767db815933091353be90dc3',
    'frontend/src/components/reactbits/MagneticPill.tsx': '3861dfc82036913bd32f849b73475c76c7be50e7736debffb3673d6ac0c3aaf8',
    'frontend/src/components/reactbits/ArabicWordReveal.tsx': '88082410d7d12260005fbf852414b04428aabc13d7c0e507c7ce3b0b4ef6d67e',
}


MEASURE = r"""
const root = document.querySelector('.hero-ambient-field');
if (!root) throw new Error('Hero background missing');
const hero = document.getElementById('home');
const bounds = element => { const r = element.getBoundingClientRect(); return {x:r.x,y:r.y,width:r.width,height:r.height,right:r.right,bottom:r.bottom}; };
const content = [...hero.querySelectorAll('h1, p, button, a')].map(element=>({tag:element.tagName,text:element.innerText,bounds:bounds(element)}));
const overlap = (a,b) => a.x < b.right-0.5 && a.right > b.x+0.5 && a.y < b.bottom-0.5 && a.bottom > b.y+0.5;
const visible = element => {const r = element.getBoundingClientRect();return getComputedStyle(element).display!=='none' && r.width>0 && r.height>0;};
const shapes = [...root.querySelectorAll('svg[data-medicine-shape]')].filter(visible).map(element=>{
 const style=getComputedStyle(element),r=bounds(element);
 return {kind:element.dataset.medicineShape,bounds:r,opacity:Number(style.opacity),stroke_width:element.getAttribute('stroke-width'),aria_hidden:element.getAttribute('aria-hidden'),focusable:element.getAttribute('focusable'),pointer_events:style.pointerEvents,user_select:style.userSelect,transform:style.transform,overlap:content.filter(item=>overlap(r,item.bounds)).map(item=>({tag:item.tag,text:item.text}))};
});
return {
 viewport:innerWidth,document_width:document.documentElement.scrollWidth,hero:bounds(hero),root:bounds(root),
 root_aria_hidden:root.getAttribute('aria-hidden'),root_pointer_events:getComputedStyle(root).pointerEvents,
 root_user_select:getComputedStyle(root).userSelect,canvas_count:root.querySelectorAll('canvas').length,
 svg_animation_tags:root.querySelectorAll('animate,animateTransform,animateMotion,set').length,
 interactive_children:root.querySelectorAll('button,a,input,[tabindex="0"],svg:not([focusable="false"])').length,
 unexpected_pointer_targets:[root,...root.querySelectorAll('*')].filter(element=>getComputedStyle(element).pointerEvents!=='none').map(element=>element.tagName),
 animations:root.getAnimations({subtree:true}).map(animation=>({state:animation.playState,type:animation.constructor.name})),
 animated_styles:[root,...root.querySelectorAll('*')].filter(element=>{const s=getComputedStyle(element);return s.animationName!=='none' || parseFloat(s.transitionDuration)>0;}).map(element=>element.tagName),
 heading:hero.querySelector('h1').innerText,content,shapes,
 ctas:[...hero.querySelectorAll('button,a')].map(element=>({text:element.innerText,href:element.getAttribute('href'),label:element.getAttribute('aria-label'),height:element.getBoundingClientRect().height})),
 chat_count:document.querySelectorAll('button[aria-label="افتح المساعد الطبي دوائي"]').length,
 background_markup:root.outerHTML,
 shape_snapshot:JSON.stringify(shapes.map(({kind,bounds,opacity,transform})=>({kind,bounds,opacity,transform})))
};
"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--base-url', default='http://127.0.0.1:4173')
    parser.add_argument('--output', default='frontend/audit/hero-static-results.json')
    args = parser.parse_args()
    for key in list(os.environ):
        if 'proxy' in key.lower():
            os.environ.pop(key, None)
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.chrome.service import Service
    from selenium.webdriver.common.by import By
    from selenium.webdriver.common.action_chains import ActionChains
    from selenium.webdriver.support.ui import WebDriverWait

    source = pathlib.Path('frontend/src/components/reactbits/HeroAmbientField.tsx').read_text(encoding='utf-8')
    css = pathlib.Path('frontend/src/components/reactbits/HeroAmbientField.css').read_text(encoding='utf-8')
    report = {'base_url': args.base_url, 'checked_at_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'source_checks': {}, 'pages': []}
    report['source_checks']['protected_files'] = {path: hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest() == expected for path, expected in BASELINES.items()}
    report['source_checks']['no_background_animation_or_listeners'] = not re.search(r'useEffect|useRef|requestAnimationFrame|setInterval|setTimeout|addEventListener|onPointer|onMouse|onClick|<canvas|DotGrid|SHOCK_|RING_', source)
    report['source_checks']['no_css_animation_or_transition'] = not re.search(r'@keyframes|\banimation\s*:|\btransition\s*:|will-change', css)
    report['source_checks']['unused_animated_dependencies_removed'] = not any(pathlib.Path('frontend/src/components/reactbits', file).exists() for file in ['DotGrid.tsx', 'DotGrid.css'])
    chrome = next(str(path) for path in [pathlib.Path(r'C:\Program Files\Google\Chrome\Application\chrome.exe'), pathlib.Path(r'C:\Program Files (x86)\Google\Chrome\Application\chrome.exe')] if path.exists())
    options = Options()
    options.binary_location = chrome
    for argument in ['--headless=new', '--no-proxy-server', '--no-sandbox', '--remote-debugging-pipe', '--disable-gpu', '--window-size=1440,1000', '--disable-search-engine-choice-screen']:
        options.add_argument(argument)
    options.set_capability('goog:loggingPrefs', {'browser': 'ALL'})
    browser = webdriver.Chrome(service=Service(str(chrome_driver(chrome))), options=options)
    browser.set_page_load_timeout(25)
    wait = WebDriverWait(browser, 15)
    screenshots = pathlib.Path(tempfile.gettempdir()) / 'dawaii-static-hero'
    screenshots.mkdir(parents=True, exist_ok=True)
    try:
        browser.execute_cdp_cmd('Emulation.setEmulatedMedia', {'features': [{'name':'prefers-reduced-motion','value':'no-preference'}]})
        for width in [360, 390, 430, 640, 1024, 1440]:
            row = {'width':width}
            try:
                browser.execute_cdp_cmd('Emulation.setDeviceMetricsOverride', {'width':width,'height':900,'deviceScaleFactor':1,'mobile':width<1024})
                browser.get(args.base_url.rstrip('/') + '/')
                wait.until(lambda driver: len(driver.find_elements(By.CSS_SELECTOR,'.hero-ambient-field svg[data-medicine-shape]')) == 7)
                browser.execute_async_script('const done=arguments[0];document.fonts.ready.then(done)')
                time.sleep(1.5)
                before = browser.execute_script(MEASURE)
                hero = browser.find_element(By.ID,'home')
                ActionChains(browser).move_to_element_with_offset(hero,-width/2+40,-hero.size['height']/2+30).click().perform()
                ActionChains(browser).move_to_element_with_offset(hero,width/2-45,-hero.size['height']/2+40).perform()
                time.sleep(1)
                after = browser.execute_script(MEASURE)
                row.update({key:value for key,value in after.items() if key not in ['background_markup','shape_snapshot']})
                row['unchanged_after_real_pointer_input'] = before['background_markup'] == after['background_markup'] and before['shape_snapshot'] == after['shape_snapshot']
                expected = 3 if width<640 else 4 if width<1024 else 7
                row['assertions'] = {
                    'shape_count':len(after['shapes'])==expected,
                    'mobile_shapes_at_corners':width>=640 or all((shape['bounds']['x']-after['root']['x']<=100 or after['root']['right']-shape['bounds']['right']<=100) and (shape['bounds']['y']-after['root']['y']<=100 or after['root']['bottom']-shape['bounds']['bottom']<=100) for shape in after['shapes']),
                    'no_central_content_overlap':all(not shape['overlap'] for shape in after['shapes']),
                    'no_horizontal_overflow':after['document_width']<=width,
                    'decorative_and_noninteractive':after['root_aria_hidden']=='true' and after['root_pointer_events']=='none' and after['root_user_select']=='none' and after['interactive_children']==0 and not after['unexpected_pointer_targets'],
                    'all_shapes_decorative':all(shape['aria_hidden']=='true' and shape['focusable']=='false' and shape['pointer_events']=='none' and shape['user_select']=='none' for shape in after['shapes']),
                    'restrained_svg_style':all(0.08<=shape['opacity']<=0.13 and shape['stroke_width']=='1.25' for shape in after['shapes']),
                    'static_background':row['unchanged_after_real_pointer_input'] and after['canvas_count']==0 and after['svg_animation_tags']==0 and not after['animations'] and not after['animated_styles'],
                    'hero_copy_preserved':after['heading']=='دواؤك بسعره الرسمي ومثيله المطابق بأمان تام',
                    'four_hero_ctas_preserved':len(after['ctas'])==4 and all(cta['height']>=48 for cta in after['ctas']),
                    'floating_chat_preserved':after['chat_count']==1,
                }
                screenshot = screenshots/f'hero-{width}.png'
                browser.save_screenshot(str(screenshot))
                row['screenshot']=str(screenshot)
                row['console_errors']=[entry for entry in browser.get_log('browser') if entry.get('level')=='SEVERE']
                row['status']='PASS' if all(row['assertions'].values()) else 'FAIL'
            except Exception as error:
                row['status']='FAIL'
                row['error']=f'{type(error).__name__}: {str(error)[:1200]}'
            report['pages'].append(row)
            print(json.dumps({'width':width,'status':row['status'],'assertions':row.get('assertions'),'error':row.get('error')},ensure_ascii=True),flush=True)
    finally:
        browser.quit()
        output=pathlib.Path(args.output)
        output.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps({'report':str(output),'source_checks':report['source_checks'],'passed':sum(row['status']=='PASS' for row in report['pages']),'total':len(report['pages'])}),flush=True)


if __name__=='__main__':
    main()
