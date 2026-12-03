import argparse
import hashlib
import json
import math
import os
import pathlib
import re
import tempfile
import time

from browser_audit import chrome_driver
from hero_static_audit import BASELINES, MEASURE


DETAILS = r"""
const root=document.querySelector('.hero-ambient-field');
const r=root.getBoundingClientRect();
const boxes=[...root.querySelectorAll('svg[data-medicine-shape]')].filter(element=>getComputedStyle(element).display!=='none').map(element=>{
 const b=element.getBoundingClientRect(),s=getComputedStyle(element);
 return {class:element.getAttribute('class'),kind:element.dataset.medicineShape,
 css_width:parseFloat(s.width),css_height:parseFloat(s.height),
 insets:{left:b.left-r.left,right:r.right-b.right,top:b.top-r.top,bottom:r.bottom-b.bottom},
 fill_opacities:[...element.querySelectorAll('[fill]:not([fill="none"])')].map(part=>parseFloat(getComputedStyle(part).fillOpacity))};
});
return {boxes,dots_opacity:parseFloat(getComputedStyle(root.querySelector('.hero-ambient-field__dots')).opacity)};
"""


def distance(a, b):
    return math.hypot(max(a['x']-b['right'],b['x']-a['right'],0),max(a['y']-b['bottom'],b['y']-a['bottom'],0))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--base-url',default='http://127.0.0.1:4173')
    parser.add_argument('--output',default='frontend/audit/hero-refined-results.json')
    parser.add_argument('--widths',nargs='+',type=int,default=[360,390,430,639,640,1023,1024,1440])
    args=parser.parse_args()
    for key in list(os.environ):
        if 'proxy' in key.lower():
            os.environ.pop(key,None)
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.chrome.service import Service
    from selenium.webdriver.common.by import By
    from selenium.webdriver.common.action_chains import ActionChains
    from selenium.webdriver.support.ui import WebDriverWait

    source=pathlib.Path('frontend/src/components/reactbits/HeroAmbientField.tsx').read_text(encoding='utf-8')
    css=pathlib.Path('frontend/src/components/reactbits/HeroAmbientField.css').read_text(encoding='utf-8')
    report={'base_url':args.base_url,'checked_at_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'source_checks':{},'pages':[]}
    report['source_checks']['protected_files']={path:hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()==expected for path,expected in BASELINES.items()}
    report['source_checks']['no_background_animation_or_listeners']=not re.search(r'useEffect|useRef|requestAnimationFrame|setInterval|setTimeout|addEventListener|onPointer|onMouse|onClick|<canvas|DotGrid|SHOCK_|RING_',source)
    report['source_checks']['no_css_animation_or_transition']=not re.search(r'@keyframes|\banimation\s*:|\btransition\s*:|will-change',css)
    chrome=next(str(path) for path in [pathlib.Path(r'C:\Program Files\Google\Chrome\Application\chrome.exe'),pathlib.Path(r'C:\Program Files (x86)\Google\Chrome\Application\chrome.exe')] if path.exists())
    options=Options()
    options.binary_location=chrome
    for argument in ['--headless=new','--no-proxy-server','--no-sandbox','--remote-debugging-pipe','--disable-gpu','--window-size=1440,1000','--disable-search-engine-choice-screen']:
        options.add_argument(argument)
    options.set_capability('goog:loggingPrefs',{'browser':'ALL'})
    browser=webdriver.Chrome(service=Service(str(chrome_driver(chrome))),options=options)
    browser.set_page_load_timeout(25)
    wait=WebDriverWait(browser,15)
    screenshots=pathlib.Path(tempfile.gettempdir())/'dawaii-refined-hero'
    screenshots.mkdir(parents=True,exist_ok=True)
    try:
        browser.execute_cdp_cmd('Emulation.setEmulatedMedia',{'features':[{'name':'prefers-reduced-motion','value':'no-preference'}]})
        for width in args.widths:
            row={'width':width}
            try:
                browser.execute_cdp_cmd('Emulation.setDeviceMetricsOverride',{'width':width,'height':900,'deviceScaleFactor':1,'mobile':width<1024})
                browser.get(args.base_url.rstrip('/')+'/')
                wait.until(lambda driver:len(driver.find_elements(By.CSS_SELECTOR,'.hero-ambient-field svg[data-medicine-shape]'))==14)
                browser.execute_async_script('const done=arguments[0];document.fonts.ready.then(done)')
                time.sleep(1.5)
                before=browser.execute_script(MEASURE)
                hero=browser.find_element(By.ID,'home')
                ActionChains(browser).move_to_element_with_offset(hero,-width/2+28,-hero.size['height']/2+28).click().perform()
                ActionChains(browser).move_to_element_with_offset(hero,width/2-28,-hero.size['height']/2+28).perform()
                time.sleep(0.4)
                after=browser.execute_script(MEASURE)
                details=browser.execute_script(DETAILS)
                row.update({key:value for key,value in after.items() if key not in ['background_markup','shape_snapshot']})
                row.update(details)
                shape_distances=[distance(shape['bounds'],content['bounds']) for shape in after['shapes'] for content in after['content']]
                pair_distances=[distance(a['bounds'],b['bounds']) for index,a in enumerate(after['shapes']) for b in after['shapes'][index+1:]]
                row['minimum_content_clearance']=min(shape_distances)
                row['minimum_shape_clearance']=min(pair_distances)
                row['minimum_hero_inset']=min(value for shape in details['boxes'] for value in shape['insets'].values())
                unchanged=before['background_markup']==after['background_markup'] and before['shape_snapshot']==after['shape_snapshot']
                row['assertions']={
                    'expected_shape_count':len(after['shapes'])==(6 if width<640 else 8 if width<1024 else 14),
                    'at_least_24px_hero_insets':row['minimum_hero_inset']>=23.9,
                    'at_least_12px_content_clearance':row['minimum_content_clearance']>=11.9,
                    'no_shape_pair_overlap':all(value>0.1 for value in pair_distances),
                    'dimensions_34_to_64px':all(33.9<=box['css_width']<=64.1 and 33.9<=box['css_height']<=64.1 for box in details['boxes']),
                    'opacity_018_to_026_and_stroke_175':all(0.18<=shape['opacity']<=0.26 and shape['stroke_width']=='1.75' for shape in after['shapes']),
                    'fills_006':all(abs(value-0.06)<0.001 for box in details['boxes'] for value in box['fill_opacities']),
                    'no_horizontal_overflow':after['document_width']<=width,
                    'static_background_after_mouse':unchanged and after['canvas_count']==0 and after['svg_animation_tags']==0 and not after['animations'] and not after['animated_styles'],
                    'decorative_and_noninteractive':after['root_aria_hidden']=='true' and after['root_pointer_events']=='none' and after['root_user_select']=='none' and after['interactive_children']==0 and not after['unexpected_pointer_targets'],
                    'all_shapes_decorative':all(shape['aria_hidden']=='true' and shape['focusable']=='false' and shape['pointer_events']=='none' and shape['user_select']=='none' for shape in after['shapes']),
                    'hero_copy_and_ctas_preserved':after['heading']=='دواؤك بسعره الرسمي ومثيله المطابق بأمان تام' and len(after['ctas'])==4 and all(cta['height']>=48 for cta in after['ctas']),
                    'floating_chat_preserved':after['chat_count']==1,
                }
                browser.execute_script("window.dispatchEvent(new Event('blur'))")
                screenshot=screenshots/f'hero-{width}.png'
                browser.save_screenshot(str(screenshot))
                row['screenshot']=str(screenshot)
                row['console_errors']=[entry for entry in browser.get_log('browser') if entry.get('level')=='SEVERE']
                row['status']='PASS' if all(row['assertions'].values()) else 'FAIL'
            except Exception as error:
                row['status']='FAIL'
                row['error']=f'{type(error).__name__}: {str(error)[:1200]}'
            report['pages'].append(row)
            print(json.dumps({'width':width,'status':row['status'],'minimum_hero_inset':row.get('minimum_hero_inset'),'minimum_content_clearance':row.get('minimum_content_clearance'),'minimum_shape_clearance':row.get('minimum_shape_clearance'),'failed_assertions':[name for name,value in row.get('assertions',{}).items() if not value],'error':row.get('error')},ensure_ascii=True),flush=True)
    finally:
        browser.quit()
        pathlib.Path(args.output).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps({'report':args.output,'source_checks':report['source_checks'],'passed':sum(row['status']=='PASS' for row in report['pages']),'total':len(report['pages'])}),flush=True)


if __name__=='__main__':
    main()
