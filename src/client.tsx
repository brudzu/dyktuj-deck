import { useState, useEffect } from "react";
import { Router, Navigation } from "@decky/ui";
import { callable, addEventListener, removeEventListener, toaster, ToastNotification } from "@decky/api";
import { FaMicrophone, FaCircle } from "react-icons/fa";
import { buttonHandler, duration } from "./controls.mjs";

type Args = Record<string, unknown>;
export type Prefs = {
  language:string; ui:string; mode:string; model:string; vocabulary:string; mic:string;
  recordKey:string; shotKey:string; hold:boolean; autoShot:boolean; keep:boolean; indicator:boolean; sound:boolean;
};
export type Status = {
  app:string; game:string; prefs:Prefs; queued:number; playing?:string; working?:string;
  recording?:string; ms:number; level:number;
  models:{name:string; size:number; key:string; installed:boolean}[];
  downloading?:{key:string; percent:number};
};
export type Summary = {
  id:string; title:string; created:number; game:string; pinned:number; state:string; duration:number;
  error:string; images:number;
};
export type Details = Summary & {
  audio:boolean; segments:{text:string;ms:number}[]; shots:{id:string;ms:number}[]; elapsed:number;
  done_model:string; model:string;
};

const rpc = callable<[string, Args], {data?:unknown; error?:string}>("request");
export async function call<T>(op:string, data:Args={}): Promise<T> {
  const res = await rpc(op, data);
  if (res.error) throw new Error(res.error);
  return res.data as T;
}

let status: Status|undefined;
let revision = 0;
let active = false;
let controlsAvailable = false;
let disconnected = false;
let actionPending = false;
const subscribers = new Set<() => void>();
function update() { subscribers.forEach(fn=>fn()); }
export function useStateView() {
  const [, refresh] = useState(0);
  useEffect(()=>{
    const fn = () => refresh(x=>x+1);
    subscribers.add(fn);
    fn();
    return ()=>{ subscribers.delete(fn); };
  },[]);
  return {status,revision,controlsAvailable,disconnected,actionPending};
}

export function t(pl:string,en:string) { return status?.prefs.ui === "en" ? en : pl; }
export function message(key:string):string {
  const text:Record<string,[string,string]> = {
    recording:["Nagrywanie","Recording"], started:["Nagrywam","Recording"],
    stopped:["Mikrofon wyłączony","Microphone off"], queued:["W kolejce","Queued"],
    working:["Trwa transkrypcja…","Transcribing…"], ready:["Notatka zapisana","Note saved"],
    failed:["Nie udało się przetworzyć nagrania","Recording could not be processed"],
    downloaded:["Model pobrany i sprawdzony","Model downloaded and verified"],
    downloadFailed:["Pobieranie przerwane","Download stopped"], cancelled:["Anulowano","Cancelled"],
    noGame:["Wróć do gry, w której zaczęto nagranie","Return to the game where recording started"],
    shot:["Zapisano zrzut","Screenshot saved"], shotBusy:["Poczekaj na zapis. Limit 30 zdjęć.","Wait for the capture. Limit of 30 frames."],
    shotFailed:["Nie udało się zapisać obrazu gry","Unable to capture the game"],
    interrupted:["Nagranie przerwane. Sprawdź zapisany plik.","Recording interrupted. Check the saved file."],
    mic:["Sprawdź wejście mikrofonowe w Steam","Check the microphone input in Steam"],
    noAudio:["Brak pliku audio","Audio unavailable"], playFailed:["Błąd odtwarzania","Playback error"],
    busy:["Zaczekaj na zakończenie bieżącej operacji","Wait for the current operation to finish"],
    checksum:["Niepoprawny plik. Pobierz model ponownie.","File check failed. Download the model again."],
    silence:["Za krótko lub brak mowy. Sprawdź mikrofon.","Too short or no speech. Check the microphone."],
    network:["Sprawdź sieć i spróbuj ponownie","Check your connection and retry"],
    space:["Za mało miejsca na dysku","Not enough disk space"],
    missing:["Pobierz model w ustawieniach","Download a model in settings"],
    invalid:["Sprawdź wprowadzoną wartość","Check your input"], duplicate:["Wybierz dwa różne przyciski","Choose two different buttons"],
    absent:["Brak notatki","Note unavailable"], binary:["Brak silnika Whisper w paczce","Whisper missing from package"],
    whisper:["Błąd Whispera. Audio pozostaje na dysku.","Whisper failed. The audio is still on disk."],
    system:["Sprawdź działanie wtyczki i Decky","Check the plugin and Decky"]
  };
  return t(...(text[key] || text.system));
}

function notify(body:string, title="Dyktuj") {
  if (!active) return;
  try {
    toaster.toast({title,body,icon:<FaMicrophone/>,duration:3200,expiration:6000,
      playSound:status?.prefs.sound ?? false,showNewIndicator:false});
  } catch { /* Notification service may be unavailable while Steam reloads. */ }
}
export function problem(e:unknown) {notify(message(e instanceof Error?e.message:"system"));}
export function game() {
  try {
    const a=Router.MainRunningApp;
    const id=a?.appid ?? Router.MainRunningAppID;
    if (id) return {app:String(id),game:a?.display_name || ("App "+id)};
    return {app:"",game:""};
  } catch {
    return {app:status?.app || "",game:status?.game || ""};
  }
}
let serial = 0;
export async function sync() {
  const seq=++serial;
  try {
    const s = await call<Status>("sync",game());
    if (!active || seq!==serial) return;
    if (status?.app!==s.app || status?.working!==s.working || status?.recording!==s.recording) revision++;
    status=s;disconnected=false;update();
  } catch {
    if (active && seq===serial) {disconnected=true;update();}
  }
}
export async function command(op:string,args:Args={}) {
  if (actionPending) return false;
  actionPending=true; update();
  try {
    await call(op,{...game(),...args});
    revision++;
    if (op==="set") keys.clear();
    await sync();
    return true;
  } catch(e) {problem(e);return false;}
  finally {actionPending=false;update();}
}
export async function toggle(panel=false) {
  if (!status || actionPending || disconnected) return;
  const starting=!status.recording;
  if (await command(starting?"start":"stop") && starting && panel)
    Navigation.CloseSideMenus();
}

export function Meter() {
  const {status:s}=useStateView();
  if (!s?.recording) return <>{message("stopped")}</>;
  return <div style={{display:"flex",alignItems:"center",gap:9,width:"100%",fontVariantNumeric:"tabular-nums"}}>
    <FaCircle size={10} color="#ff6a6e"/> REC {duration(s.ms)}
    <div style={{height:6,background:"#ffffff24",flex:1,borderRadius:6,minWidth:54}}>
      <div style={{height:"100%",width:s.level+"%",borderRadius:6,background:s.level>93?"#ff9663":"#69e7cd"}}/>
    </div>
  </div>;
}

const keys=buttonHandler((action:string)=>{
  if (!active || !status || disconnected) return;
  const app = game().app;
  if (action==="recordKey" && (app || status.recording)) void toggle();
  if (action==="shotKey" && status.recording && app) void command("shot");
});

type Event = {kind:string; id:string; title?:string; ms?:number; level?:number; error?:string};
let live:ToastNotification|undefined;
let reminder:number|undefined;
function hideIndicator() {
  window.clearInterval(reminder);
  live?.dismiss();
  live=undefined;
}
function showIndicator() {
  if(!active) return;
  try {
    live=toaster.toast({title:"Dyktuj",body:<Meter/>,playSound:false,showNewIndicator:false,
      duration:9500,expiration:10000});
  } catch { /* Fallback to the meter in Quick Access. */ }
}
function handleEvent(e:Event) {
  if (!active) return;
  if (e.kind==="level") {
    if (status?.recording===e.id && status) {
      status={...status,level:e.level||0,ms:e.ms||0};
      update();
    }
    return;
  }
  revision++;
  if (e.kind==="started") {
    hideIndicator();
    if (status) status={...status,recording:e.id,ms:0,level:0};
    if (status?.prefs.indicator) {
      showIndicator();
      reminder=window.setInterval(()=>{if(status?.recording) showIndicator();else hideIndicator();},10000);
    } else notify(message("started"));
  }
  if (e.kind==="queued" || e.kind==="stopped" || (e.kind==="failed" && status?.recording===e.id)) {
    hideIndicator();
    if (status) status={...status,recording:undefined,ms:0,level:0};
    if (e.kind==="queued") notify(t("Nagranie zapisane. Transkrypcja po grze.","Recording saved. Transcription after play."));
    if (e.kind==="stopped" && status?.working) notify(t("Nagranie dodane do kolejki","Recording added to queue"));
  }
  if (e.kind==="ready") notify(e.title||message("ready"),"Dyktuj · "+message("ready"));
  if (e.kind==="shot" && e.ms) notify(message("shot")+" · "+duration(e.ms));
  if (["working","downloaded","shotFailed","playFailed"].includes(e.kind)) notify(message(e.kind));
  if (e.error) notify(message(e.error));
  update();
  void sync();
}
export function connect(){
  active=true;
  const events=addEventListener<[Event]>("dyktuj",handleEvent);
  let stop: (()=>void)|undefined;
  try {
    const hook=SteamClient.Input.RegisterForControllerStateChanges(changes=>{
      if(status && active) keys.handle(changes,status.prefs);
    });
    controlsAvailable=true;
    stop=()=>hook.unregister();
  } catch { controlsAvailable=false; }
  void sync();
  const interval=window.setInterval(()=>void sync(),3500);
  return ()=>{
    active=false;
    window.clearInterval(interval);
    hideIndicator();
    keys.clear();
    removeEventListener("dyktuj",events);
    stop?.();
  };
}
