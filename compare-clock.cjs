const {chromium}=require('playwright-core'),fs=require('fs')
;(async()=>{
 const browser=await chromium.launch({channel:'msedge'})
 try{
 const ids=process.argv.slice(2)
 if(!ids.length)ids.push('20261222-090920-009934','20261222-093303-180670','20261222-093548-905464')
 const results={}
 for(const id of ids){
 const row=results[id]={}
 const page=await browser.newPage({timezoneId:'Asia/Shanghai'})
 page.setDefaultTimeout(3000)
 const errors=[]
 page.on('pageerror',e=>errors.push(e.message))
 await page.clock.install({time:new Date('2026-01-01T02:00:00Z')})
 await page.route('**/*',r=>r.request().url()==='https://preview.invalid/'?r.fulfill({contentType:'text/html; charset=utf-8',body:fs.readFileSync('runs/'+id+'/index.html')}):r.abort())
 await page.goto('https://preview.invalid/')
 const read=()=>page.evaluate(()=>['time','count','toggle'].map(k=>document.getElementById(k).innerText.trim()).join(' '))
 const click=k=>page.locator('#'+k).click()
 const skip=n=>page.clock.fastForward(n)
 const log=async label=>{row[label]=await read()}

 await log('start')
 for(const width of [1280,390,320]){
 await page.setViewportSize({width,height:width===320?568:800})
 row[width]=await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)
 if(width===390)await page.screenshot({path:require('path').join(require('os').tmpdir(),id+'.png')})
 }
 await click('toggle'); await skip(3200);await click('toggle');await log('pause')
 await skip(3000);await log('hold');await click('toggle');await skip(2100);await log('resume')
 await click('reset');await log('reset');await click('rest');await log('rest')
 await click('toggle');await skip(301000);await log('rest end')
 await click('focus');await click('reset');await click('toggle');await skip(1501000);await log('finish');await skip(5000);await log('count once')
 await page.reload();await log('reload')
 await click('focus'); await click('reset');await click('toggle');await skip(60000);await log('running')
 await page.reload();await log('restore running')
 await click('reset');await click('toggle');await skip(60000);await click('toggle');await log('paused')
 await page.reload();await log('restore paused')
 await click('reset');await skip(86400000);await log('tomorrow')
 row.errors=errors.length
 await page.close()
 }
 console.table(Object.fromEntries(Object.keys(results[ids[0]]).map(k=>[k,Object.fromEntries(ids.map(id=>[id,results[id][k]]))])))
 const expected=results[ids[0]]
 if(ids.some(id=>results[id].errors || ![320,390,1280].every(k=>results[id][k])))process.exitCode=1
 if(JSON.stringify(expected)!==JSON.stringify(results[ids.at(-1)]))process.exitCode=1
 }finally{await browser.close()}
})()
