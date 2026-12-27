'use strict';
const {chromium}=require(process.env.HALVETH_PLAYWRIGHT||'playwright');
const {pathToFileURL}=require('node:url');
const assert=require('node:assert/strict');
const path=require('node:path');
const fs=require('node:fs/promises');
(async()=>{
const browser=await chromium.launch({executablePath:process.env.HALVETH_BROWSER||undefined});
try{
for(const [w,h] of [[1440,940],[390,844],[320,640]]){
 const file=path.resolve(__dirname,'../docs/etagen.html');
 const page=await browser.newPage({viewport:{width:w,height:h},offline:true,deviceScaleFactor:1});
 let errors=[],external=[];
 page.on('pageerror',e=>errors.push(String(e)));
 page.on('request',req=>{if(!req.url().startsWith('file:'))external.push(req.url())});
 const base=pathToFileURL(path.resolve(file)).href;

 page.setDefaultTimeout(2800);
 const press=async id=>page.locator('#'+id).click();
 const value=async id=>page.locator('#'+id).textContent();
 const wait=async s=>page.waitForFunction(x=>document.querySelector('#draft-note').textContent.includes(x),s);
 await page.goto(base+'#ende');
 const initial=await value('fact');
 await press('edit');
 await press('save');await wait('ausfüllen');
 await page.fill('#reading','Mögliche Lesart · die beiden Zeitpunkte liegen dicht beieinander.');await page.fill('#why','Übung · Zeitbezug genauer benannt.');
 await page.keyboard.press('ArrowLeft');assert((await value('point')).includes('ende'));
 await press('save');await wait('V1');
 await page.fill('#boundary','Ein messbarer Abstand benennt noch keinen Auslöser.');
 await press('ready');await wait('V2');

 const [download]=await Promise.all([page.waitForEvent('download'),press('download')]);
 const content=JSON.parse(await fs.readFile(await download.path(),'utf8'));
 assert.equal(content.versions.length,2);
 assert.equal(content.versions[1][2],'READY_FOR_REVIEW');
 await page.fill('#why','Noch änderbar');
 assert.equal(await value('edit-status'),'IN ARBEIT');
 await press('close');assert.equal(initial,await value('fact'));
 await page.goto(base+'#paket');await page.reload();
 await press('edit');
 const upload=async data=>page.setInputFiles('#import',{name:'Probe.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(data))});
 const changed=structuredClone(content);changed.versions[0][3]='Anders';
 await upload(changed);await wait('Prüfsumme');
 await upload({...content,base:'0'.repeat(64)});await wait('Ausgangsfassung');
 await upload(content);await wait('Verlauf geprüft');
 assert.equal(await page.inputValue('#boundary'),content.versions[1][4]);
 await page.selectOption('#version','1');assert.equal(await page.inputValue('#boundary'),content.versions[0][4]);
 await page.fill('#why','Frühere Version als Ausgangspunkt');await press('save');await wait('V3');
 await upload(content);await wait('Zweiter Verlauf');
 await press('close');assert.equal(initial,await value('fact'));
 assert(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth));
 assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
 console.log({w,h,versions:3,invalid:3,errors,external});await page.close();
}
}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exit(1)})
