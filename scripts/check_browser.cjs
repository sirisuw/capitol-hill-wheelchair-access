const {spawn}=require('child_process');
const fs=require('fs'), os=require('os'), path=require('path'), assert=require('assert/strict');
const {pathToFileURL}=require('url');
process.chdir(path.resolve(__dirname,'../docs'));
const profile=fs.mkdtempSync(path.join(os.tmpdir(),'unverified-ground-'));
const child=spawn('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',['--headless=new','--disable-extensions','--no-first-run','--remote-debugging-port=0','--user-data-dir='+profile,'about:blank'],{windowsHide:true,stdio:'ignore'});
const wait=ms=>new Promise(r=>setTimeout(r,ms));
(async()=>{
  const info=path.join(profile,'DevToolsActivePort');
  for(let i=0;i<100&&!fs.existsSync(info);i++)await wait(80);
  const port=fs.readFileSync(info,'utf8').split(/\r?\n/)[0];
  const targets=await (await fetch('http://127.0.0.1:'+port+'/json/list')).json();
  const ws=new WebSocket(targets.find(t=>t.type==='page'&&t.url==='about:blank').webSocketDebuggerUrl);
  await new Promise(r=>ws.onopen=r);
  let id=0;
  const pending=new Map(), errors=[];
  ws.onmessage=e=>{const m=JSON.parse(e.data);if(m.method==='Runtime.exceptionThrown')errors.push(m.params.exceptionDetails.text);
    if(pending.has(m.id)){const p=pending.get(m.id);pending.delete(m.id);m.error?p.reject(m.error):p.resolve(m.result);}
  };
  const call=(method,params={})=>new Promise((resolve,reject)=>{pending.set(++id,{resolve,reject});ws.send(JSON.stringify({id,method,params}));});
  const js=async expression=>(await call('Runtime.evaluate',{expression,returnByValue:true})).result.value;
  const gradeControlCentered=()=>js(`(() => {
    const label=document.querySelector(".map-tools label").getBoundingClientRect();
    const map=document.querySelector("#map").getBoundingClientRect();
    return Math.abs((label.left+label.right)/2-(map.left+map.right)/2)<2;
  })()`);
  const mapStopsVisible=()=>js(`(() => {
    const viewport = document.querySelector("#map").getBoundingClientRect();
    return [...document.querySelectorAll("#overlay .poi, #overlay .poi-label")].every(element => {
      const box = element.getBoundingClientRect();
      return box.bottom <= viewport.bottom - 4 && box.top >= viewport.top + 4 &&
        box.left >= viewport.left && box.right <= viewport.right;
    });
  })()`);
  const view=(width,height)=>call('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile:false});
  const load=async name=>{
    const nav=await call('Page.navigate',{url:pathToFileURL(path.resolve(name)).href});assert.ok(!nav.errorText,nav.errorText);
    for(let i=0;i<50;i++){await wait(80);if(await js('document.readyState==="complete" && location.pathname.endsWith('+JSON.stringify(name)+')'))return;}
    throw Error('Page did not load: '+name);
  };
  const shot=async (file,width,height)=>{
    const {data}=await call('Page.captureScreenshot',{format:'png',captureBeyondViewport:true,clip:{x:0,y:0,width,height,scale:1}});
    fs.writeFileSync(file,Buffer.from(data,'base64'));
  };
  await call('Runtime.enable'); await call('Page.enable');
  await view(1360,1070);await load('index.html');
  assert.ok(await mapStopsVisible(), 'All map stops and labels fit the overview');
  await view(1360,720);
  await load('index.html');
  assert.ok(await gradeControlCentered(), 'Grade control is centered in a short desktop viewport');
  assert.ok(await mapStopsVisible(), 'Map stops fit a short desktop viewport');
  assert.ok(await js('document.querySelector("#map").getBoundingClientRect().bottom <= innerHeight'), 'Map bottom is visible on a short desktop');
  await view(1166,744);
  await load('index.html');
  assert.ok(await gradeControlCentered(), 'Grade control is centered at 1166×744');
  assert.ok(await mapStopsVisible(), 'Map stops and labels fit at 1166×744');
  await js('document.querySelector("#show-grades").click()');
  assert.ok(await js(`(() => {
    const canvas = document.querySelector("#map").getBoundingClientRect();
    const legend = document.querySelector("#grade-panel").getBoundingClientRect();
    return canvas.height >= 340 && legend.bottom <= innerHeight &&
      document.documentElement.scrollWidth === document.documentElement.clientWidth;
  })()`), 'The map and full grade legend fit at 1166×744');
  await js('document.querySelector("#reset-map").click()');
  await view(1360,1070);
  await wait(150);
  assert.ok(await gradeControlCentered(), 'Grade control is centered over the map');
  assert.equal(await js('document.querySelectorAll(".walk").length'),3);
  assert.equal(await js('document.querySelectorAll(".route").length'),3);
  assert.equal(await js('document.querySelector("#count-paired").textContent'),'19');
  assert.equal(await js('document.querySelector("#count-ambiguous").textContent'),'13');
  const map=await js('document.querySelector("svg").getAttribute("viewBox")');
  const tiles=await js('[...document.images].filter(i=>i.naturalWidth>0).length');
  console.log('USGS tiles loaded',tiles);

  assert.equal(await js('document.querySelectorAll(".profile-strip").length'),2);
  assert.match(await js('document.querySelector(".route-profile[data-profile=west] p").textContent'),/80\.2%/);
  assert.match(await js('document.querySelector(".route-profile[data-profile=park] p").textContent'),/10\.0%/);
  assert.ok(await js('document.querySelector(".route-profile[data-profile=park] .profile-crossing")!==null'));
  await js('document.querySelector("#show-nagle").click()');
  assert.match(await js('document.querySelector("#crossing-detail").textContent'),/No in-person observation/);
  assert.match(await js('document.querySelector("#crossing-detail").textContent'),/Aerial review/);
  assert.ok(await js('!document.querySelector("#show-clusters") && !document.querySelector(".desktop-map")'));
  await js('document.querySelector("#reset-map").click()');
  await js('window.scrollTo(0,0)');
  await shot('assets/images/desktop.png',1360,1070);
  await js('document.querySelector(`[data-route="park"]`).click()');
  assert.equal(await js('document.querySelectorAll(".route").length'),1);
  assert.equal(await js('document.querySelector("#map").dataset.focused'),'park');
  assert.match(await js('document.querySelector("#map-desc").textContent'),/Focused on Cal Anderson Park/);
  assert.match(await js('document.querySelector(".walk.park .walk-grade").textContent'),/%/);
  await js('document.querySelector("#show-grades").click()');
  assert.equal(await js('document.querySelectorAll(".grade-hit").length'),780);
  assert.equal(await js('document.querySelector("#grade-panel").hidden'),false);
  assert.equal(await js('document.querySelector("#crossing-panel").hidden'),true);
  const gradeTarget = await js(`[...document.querySelectorAll("[data-grade-edge]")].map(line => {
    const p = line.getPointAtLength(line.getTotalLength()/2).matrixTransform(line.getScreenCTM());
    return [Math.round(p.x),Math.round(p.y)];
  }).find(([x,y]) => document.elementFromPoint(x,y)?.matches("[data-grade-edge]"))`);
  assert.ok(gradeTarget, "A visible grade link is clickable");
  const [x,y] = gradeTarget;
  await call('Input.dispatchMouseEvent',{type:'mousePressed',x,y,button:'left',clickCount:1});
  await call('Input.dispatchMouseEvent',{type:'mouseReleased',x,y,button:'left',clickCount:1});
  if(process.env.CAPITOL_HILL_QA_IMAGE) await shot(process.env.CAPITOL_HILL_QA_IMAGE,1360,1070);
  assert.match(await js('document.querySelector("#grade-detail").textContent'),/Estimated grade (unknown|[0-9.]+%)/);
  await js('document.querySelector("#reset-map").click()');
  assert.equal(await js('document.querySelector("#show-grades").checked'),false);
  assert.equal(await js('document.body.dataset.scene'),'1');
  assert.equal(await js('document.querySelectorAll(".route").length'),3);
  await js('document.querySelector("[data-crossing-way]").dispatchEvent(new MouseEvent("click",{bubbles:true}))');
  assert.match(await js('document.querySelector("#crossing-detail").textContent'),/inventory|OSM|ramp/);
  await js('document.querySelector(`[data-route="park"]`).click()');

  await js('document.querySelector("[data-mode=\\"2\\"]").focus()');
  await call('Input.dispatchKeyEvent',{type:'keyDown',key:' ',code:'Space',windowsVirtualKeyCode:32});
  await call('Input.dispatchKeyEvent',{type:'keyUp',key:' ',code:'Space',windowsVirtualKeyCode:32});
  await wait(180);
  assert.equal(await js('document.body.dataset.scene'),'2');
  assert.match(await js('document.querySelector(".route-profile[data-profile=park] p").textContent'),/No modeled path/);
  assert.equal(await js('document.querySelector("#map").dataset.focused'),'');
  assert.equal(await js('document.querySelectorAll(".walk.excluded").length'),1);
  assert.equal(await js('document.querySelector("svg").getAttribute("viewBox")'),map);
  assert.equal(await js('document.querySelectorAll(".route").length'),2);
  assert.match(await js('document.querySelector(".walk.library").textContent'),/cannot be evaluated/);
  await shot('assets/images/crossing-check.png',1360,1070);
  await view(390,844);await wait(250);
  assert.ok(await mapStopsVisible(), 'Map stops fit the mobile viewport');
  assert.ok(await gradeControlCentered(), 'Grade control is centered over the map');
  assert.ok(await js('document.documentElement.scrollWidth===document.documentElement.clientWidth'));
  await shot('assets/images/mobile.png',390,Math.ceil(await js('document.body.scrollHeight')));
  await view(320,780);await wait(250);
  assert.ok(await gradeControlCentered(), 'Grade control is centered over the map');
  assert.ok(await js('document.documentElement.scrollWidth===document.documentElement.clientWidth'));
  await load('sql.html');
  assert.ok(await js('document.body.textContent.toLowerCase().includes("distinct ramp pairs")'));
  await load('case-study.html');
  assert.ok(await js('document.body.textContent.includes("Reconcile the two inventories")'));
  assert.ok(await js('document.getElementById("arcgis-pro")'));
  assert.ok(await js('document.querySelector("[download]").href.endsWith(".ipynb")'));
  for(const page of ["case-study.html","sql.html"]){
    await load(page);
    assert.ok(await js('document.documentElement.scrollWidth===document.documentElement.clientWidth'));
  }
  await call('Network.enable');
  await call('Network.setBlockedURLs',{urls:['*network.js']});
  await load('index.html');
  assert.equal(await js('document.querySelectorAll("[data-mode]:disabled").length'),2);
  assert.match(await js('document.querySelector("#view-note").textContent'),/could not be loaded/);
  assert.equal(await js('document.querySelector("#show-grades").disabled'),true);
  assert.deepEqual(errors,[]);
  console.log('Desktop, mobile, keyboard, evidence counts, and docs passed.');
  ws.close();
})().catch(e=>{console.error(e);process.exitCode=1}).finally(()=>{child.kill();setTimeout(()=>process.exit(process.exitCode||0),100);});
