const {chromium}=require('playwright-core')
const html=require('fs').readFileSync(0,'utf8')
;(async()=>{
 const browser=await chromium.launch({channel:'msedge',chromiumSandbox:true})
 const result={errors:[],checks:[]}
 try{
  for(const width of [1280,390]){
   const context=await browser.newContext({viewport:{width,height:820},serviceWorkers:'block',acceptDownloads:false,offline:true})
   await context.route('**/*',route=>route.request().url()==='https://preview.invalid/'&&route.request().isNavigationRequest()?route.fulfill({
     contentType:'text/html; charset=utf-8',body:html,
     headers:{'Content-Security-Policy':"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; form-action 'none'; base-uri 'none'"}
   }):route.abort())
   const page=await context.newPage()
   page.setDefaultTimeout(3500)
   page.on('pageerror',e=>result.errors.push(e.message.slice(0,250)))
   await page.goto('https://preview.invalid/')
   if(!await page.title()||!(await page.locator('body').innerText()).trim())result.errors.push('页面标题或正文为空')
   if(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+3))result.errors.push(width+'px 出现横向溢出')
   if(width===1280 && process.argv[2] && !result.errors.length){
    await page.screenshot({path:process.argv[2],type:'jpeg',quality:86,animations:'disabled',timeout:3000}).catch(()=>{})
   }
   const control=page.locator('[data-smoke]').first()
   if(await control.count()){
    const before=await page.locator('body').innerHTML()
    await control.click()
    await page.waitForTimeout(300)
    if(before===await page.locator('body').innerHTML())result.errors.push('点击 data-smoke 元素后未发现页面变化')
   }else result.errors.push('缺少可独立点击的 data-smoke 控件')
   result.checks.push(width+'px 标题、正文、宽度、点击和脚本异常检查')
   await context.close()
  }
 }finally{await browser.close()}
 process.stdout.write(JSON.stringify(result))
})().catch(e=>{console.error(e.message);process.exitCode=1})
