import { work } from "../workdir.mjs";
import { openChrome, pause } from "../../web/tests/chrome.js";
import { writeFileSync } from "node:fs";
const S=work("");
await Promise.all([["wide",1280,"light"],["narrow",390,"dark"]].map(async([n,w,mode])=>{
 const p=await openChrome("file://"+S+"/page4/index.html",w,860,{ready:"document.readyState==='complete'"});
 await p.send("Emulation.setDeviceMetricsOverride",{width:w,height:860,deviceScaleFactor:1,mobile:w<800});await p.send("Emulation.setEmulatedMedia",{features:[{name:"prefers-color-scheme",value:mode}]});await pause(900);
 if(n==="narrow")await p.run("(()=>{document.querySelector('[data-v=sol-all]').click();const c=document.getElementById('cut');c.value=20;c.oninput();document.querySelector('details').open=true})()");await pause(500);
 const h=await p.run("document.documentElement.scrollHeight");const {data}=await p.send("Page.captureScreenshot",{format:"png",captureBeyondViewport:true,clip:{x:0,y:0,width:w,height:h,scale:1}});
 writeFileSync(`${S}/p4-${n}.png`,Buffer.from(data,"base64"));
 console.log(n,h,"overflow",await p.run("document.documentElement.scrollWidth-innerWidth"),"missing",await p.run("[...document.images].filter(i=>!i.naturalWidth).length"),"name",await p.run("document.getElementById('name').textContent"),p.errors);await p.close()}));
