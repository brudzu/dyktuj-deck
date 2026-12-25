// Load the actual Rollup artifact against a small, isolated Decky API adapter.
import assert from "node:assert/strict";
import {test} from "node:test";
import {JSDOM} from "jsdom";
import React, {act} from "react";
import * as jsx from "react/jsx-runtime";
import {createRoot} from "react-dom/client";

test("built plugin, controller, library, reader, rename, retry, delete and teardown", async()=>{
  const dom=new JSDOM("<div id='root'></div>");
  const win=dom.window;
  const h=React.createElement;
  let hook, listener, modal, closed=false;
  const events=[];
  const data={prefs:{language:"pl",ui:"pl",model:"small",recordKey:"L4",shotKey:"R4",autoShot:true,keep:true,
    indicator:true,hold:false,vocabulary:"",mic:"",mode:"normal",sound:false},game:"Góra",app:"15",
    models:[{key:"small",name:"Small",size:487601967,installed:true}],ms:0,level:0};
  const item={id:"nid",state:"ready",audio:true,created:Date.now(),duration:8200,game:"Góra",
    title:"Klucz",shots:[{ms:0,id:"img"}],segments:[{ms:500,text:"Na północ od mostu."}],images:1};
  const items=[item];
  const api={
    _version:3,
    addEventListener(_,fn){listener=fn;return fn;},
    removeEventListener(_,fn){assert.equal(listener,fn);listener=null;},
    toaster:{toast({title}){events.push(title);return {dismiss(){}};}},
    callable:route=>async(op,args)=>{
      assert.equal(route,"request");
      events.push(op);
      if(op==="start"){data.recording="id";listener({kind:"started",id:"id"});}
      if(op==="stop"){delete data.recording;listener({kind:"stopped"});}
      if(op==="sync")return {data:structuredClone(data)};
      if(op==="list")return {data:{items,total:items.length,offset:0}};
      if(op==="details")return {data:structuredClone(item)};
      if(op==="set")data.prefs[args.key]=args.value;
      if(op==="preview")return {data:"data:image/jpeg;base64,QQ=="};
      if(op==="mics")return {data:[]};
      if(op==="rename")item.title=args.title;
      if(op==="delete")items.pop();
      if(op==="play")data.playing=item.id;
      return {};
    }
  };
  Object.assign(globalThis,{
    window:win, document:win.document, SP_REACT:React, SP_JSX:jsx, IS_REACT_ACT_ENVIRONMENT:true,
    SteamClient:{Input:{RegisterForControllerStateChanges(f){hook=f;return {unregister(){hook=null;}};}}},
    DFL:{
      Router:{MainRunningApp:{appid:15,display_name:"Góra"}},Navigation:{CloseSideMenus(){closed=true;}},
      PanelSection:"section",PanelSectionRow:"div",DialogButton:"button",ButtonItem:"button",
      Focusable:"div",ModalRoot:"article",ConfirmModal:()=>null,
      ToggleField:({label,onChange,checked})=>h("button",{onClick:()=>onChange(!checked)},label),
      DropdownItem:({label,rgOptions,selectedOption,onChange})=>h("select",{
        "aria-label":label,value:selectedOption,onChange:e=>onChange({data:e.target.value})},
        rgOptions.map(o=>h("option",{value:o.data,key:o.data},o.label))),
      TextField:({value,onChange})=>h("input",{value,onChange}),
      showModal:node=>{modal=node;return {Close:()=>{modal=null;}};}
    }
  });
  win.__DECKY_SECRET_INTERNALS_DO_NOT_USE_OR_YOU_WILL_BE_FIRED_deckyLoaderAPIInit={connect:()=>api};
  const plugin=(await import("../dist/index.js")).default();
  const root=createRoot(document.querySelector("#root"));
  const click=async name=>{
    const button=[...document.querySelectorAll("button")].find(b=>b.textContent.includes(name));
    assert.ok(button,"missing button "+name+" in "+document.body.textContent);
    assert.ok(!button.disabled);
    await act(async()=>button.click());
  };
  try {
    await act(async()=>root.render(plugin.content));
    await click("Nagraj notatkę");
    assert.ok(closed);
    await act(async()=>listener({kind:"level",id:"id",ms:5000,level:45}));
    assert.match(document.body.textContent,/00:05/);
    await act(async()=>hook([{unControllerIndex:1,ulUpperButtons:1024}]));
    assert.ok(events.includes("shot"));
    await act(async()=>hook([{unControllerIndex:1,ulUpperButtons:512}]));
    assert.ok(events.includes("stop"));
    await click("Ustawienia");
    assert.ok(document.querySelector("select[aria-label='Model Whisper']"));
    await click("Wróć");
    await click("Klucz");
    assert.ok(document.querySelector("img"));
    assert.match(document.body.textContent,/Na północ/);
    await click("Powiększ");
    assert.ok(modal);
    await click("Odsłuchaj");
    await click("Zmień tytuł");
    await click("Zapisz tytuł");
    await click("Transkrybuj ponownie");
    await click("Usuń");
    assert.equal(items.length,1);
    await act(async()=>modal.props.onOK());
    assert.equal(items.length,0);
    for(const ev of ["preview","play","rename","retry","delete"])assert.ok(events.includes(ev));
  } finally {
    await act(async()=>root.unmount());
    plugin.onDismount();
    win.close();
  }
  assert.equal(hook,null);assert.equal(listener,null);
});
