import { useEffect, useState, ReactNode } from "react";
import { definePlugin } from "@decky/api";
import { ButtonItem, ConfirmModal, DialogButton, DropdownItem, Focusable, ModalRoot,
  PanelSection, PanelSectionRow as Row, showModal, TextField, ToggleField } from "@decky/ui";
import { FaMicrophone, FaCamera, FaPlay, FaStop, FaThumbtack, FaTrashAlt, FaArrowLeft, FaChevronRight,
  FaPen, FaCog, FaRegFileAlt, FaDownload, FaGamepad, FaRedo, FaCheck } from "react-icons/fa";
import { call, command, connect, Details, message, Meter, problem, Status, Summary, sync, t, toggle, useStateView } from "./client";
import { duration, timeline } from "./controls.mjs";

type Option = [string,string];
type Page = {items:Summary[];total:number;offset:number};
function Block({children}:{children:ReactNode}) {
  return <Row><div style={{fontSize:13,lineHeight:1.45,overflowWrap:"anywhere",padding:"6px 0",color:"#c9d6e0"}}>{children}</div></Row>;
}
function Action({children,click,disabled,primary,danger}:{children:ReactNode;click:()=>void;
  disabled?:boolean;primary?:boolean;danger?:boolean}){
  return <Row><DialogButton disabled={disabled} onClick={click}
    style={{width:"100%",padding:"10px 12px",minHeight:42,display:"flex",alignItems:"center",gap:10,
      textAlign:"left",lineHeight:"1.3",borderRadius:4,whiteSpace:"normal",overflowWrap:"anywhere",
      ...(primary?{background:"#58c3fb",color:"#071e30",fontWeight:600}:{}),
      ...(danger?{background:"#842f3c",color:"#fff"}:{})}}>
    {children}
  </DialogButton></Row>;
}
function Select({label,options,value,change}:{label:string;options:Option[];value:string;change:(v:string)=>void}) {
  return <Row><DropdownItem label={label} layout="below" selectedOption={value}
    rgOptions={options.map(([data,label])=>({data,label}))} onChange={o=>change(o.data)}/></Row>;
}
function Back({go}:{go:()=>void}){
  return <Action click={go}><FaArrowLeft/>{t("Wróć do notatek","Back to notes")}</Action>;
}
const date=(v:number)=>new Date(v).toLocaleString(t("pl-PL","en-GB"),{
  month:"short",day:"numeric",hour:"2-digit",minute:"2-digit"});
function confirm(title:string, text:string, fn:()=>void) {
  showModal(<ConfirmModal strTitle={title} strDescription={text}
    strOKButtonText={t("Usuń","Delete")} strCancelButtonText={t("Anuluj","Cancel")} onOK={fn}/>);
}
function Settings({s,back}:{s:Status;back:()=>void}) {
  const {controlsAvailable}=useStateView();
  const p=s.prefs;
  const [vocab,setVocab]=useState(p.vocabulary);
  const [mics,setMics]=useState<Option[]>([]);
  useEffect(()=>{
    call<{key:string;name:string}[]>("mics").then(list=>setMics(list.map(m=>[m.key,m.name]))).catch(problem);
  },[]);
  const set=(key:string,value:string|boolean)=>void command("set",{key,value});
  const flag=(key:"keep"|"autoShot"|"indicator"|"sound"|"hold",label:string,description?:string)=>
    <Row><ToggleField label={label} description={description} checked={p[key]} onChange={v=>set(key,v)}/></Row>;
  const bindings:Option[]=[["off",t("Wyłączony","Off")],["L4","L4"],["R4","R4"],["L5","L5"],["R5","R5"]];
  const model=s.models.find(m=>m.key===p.model)!;
  return <>
    <PanelSection>
      <Back go={back}/>
      <Select label={t("Język panelu","Panel language")} value={p.ui} options={[["pl","Polski"],["en","English"]]} change={v=>set("ui",v)}/>
    </PanelSection>
    <PanelSection title={t("Transkrypcja lokalna","Offline transcription")}>
      <Select label={t("Język nagrania","Speech language")} value={p.language}
        options={[["pl","Polski"],["en","English"],["auto",t("Wykryj język","Detect language")]]} change={v=>set("language",v)}/>
      <Select label={t("Tryb pracy","Processing")} value={p.mode} change={v=>set("mode",v)}
        options={[["normal",t("Zwykły · 4 wątki","Normal · 4 threads")],["eco",t("Oszczędny · 2 wątki","Eco · 2 threads")],["later",t("Po zakończeniu gry","After the game")]]}/>
      <Select label={t("Model Whisper","Whisper model")} value={p.model}
        options={s.models.map(m=>[m.key,(m.installed?"✓ ":"")+m.name])} change={v=>set("model",v)}/>
      <Block>{model.name} · {(model.size/1e6).toFixed(0)} MB<br/>{model.installed?t("Na Decku","On this Deck"):t("Pobieranie z Hugging Face","Download from Hugging Face")}</Block>
      {s.downloading ? <Action click={()=>void command("cancel")}>
        <FaStop/>{t("Anuluj pobieranie","Cancel download")} · {s.downloading.percent}%
      </Action> : model.installed ?
        <Action click={()=>confirm(t("Usunąć model?","Remove model?"),model.name,()=>void command("uninstallModel",{key:p.model}))}>
          <FaTrashAlt/>{t("Usuń model z dysku","Remove model")}
        </Action> : <Action primary click={()=>void command("download",{key:p.model})}><FaDownload/>{t("Pobierz model","Download model")}</Action>}
      <Block>{t("Model działa na procesorze. Nagrania i zrzuty pozostają na Decku.","CPU inference. Audio and screenshots stay on this Deck.")}</Block>
      <Row><TextField label={t("Słownik nazw i terminów","Names and vocabulary")} value={vocab}
        placeholder="Dungeon Crawler, NPC, SteamOS" onChange={e=>setVocab(e.target.value.slice(0,320))}/></Row>
      {p.vocabulary!==vocab && <Action click={()=>set("vocabulary",vocab)}><FaCheck/>{t("Zapisz słownik","Save vocabulary")}</Action>}
    </PanelSection>
    <PanelSection title={t("Nagrywanie","Capture")}>
      <Select label={t("Mikrofon","Microphone")} value={p.mic} change={v=>set("mic",v)}
        options={[["",t("Domyślny w SteamOS","SteamOS default")],...mics,
          ...(p.mic && !mics.some(m=>m[0]===p.mic)?[[p.mic,t("Odłączony","Disconnected")] as Option]:[])]}/>
      {flag("keep",t("Zachowuj nagrania","Keep audio"),t("Odsłuch i ponowna transkrypcja. Po wyłączeniu usuwam WAV po udanej transkrypcji.","Enables playback and retry. When off, WAV is removed after success."))}
      {flag("autoShot",t("Zrzut na początku nagrania","Screenshot on start"),t("Tylko podczas gry","Only while playing"))}
      {flag("indicator",t("Wskaźnik REC nad grą","Live REC notifications"))}
      {flag("sound",t("Dźwięk powiadomień","Notification sound"))}
    </PanelSection>
    <PanelSection title={t("Skróty w grze","In-game shortcuts")}>
      {!controlsAvailable && <Block>{t("Brak dostępu do przycisków. Użyj panelu.","Controller unavailable. Use the panel.")}</Block>}
      <Select label={t("Start i stop","Start and stop")} options={bindings} value={p.recordKey} change={v=>set("recordKey",v)}/>
      {flag("hold",t("Przytrzymaj przez 0,5 s","Hold for 0.5 seconds"))}
      <Select label={t("Dodatkowy zrzut","Extra screenshot")} options={bindings} value={p.shotKey} change={v=>set("shotKey",v)}/>
      <Block>{t("Wybierz wolne przyciski. Gra może równocześnie otrzymywać ich sygnał.","Use unassigned buttons. Steam Input can still pass them to your game.")}</Block>
      <Back go={back}/>
    </PanelSection>
  </>;
}

function Picture({id,shot,ms}:{id:string;shot:string;ms:number}){
  const [img,setImg]=useState("");
  useEffect(()=>{
    let live=true;
    call<string>("preview",{id,shot}).then(url=>{if(live)setImg(url)}).catch(()=>setImg("error"));
    return ()=>{live=false};
  },[id,shot]);
  const enlarge=async()=>{
    try {
      const url=await call<string>("preview",{id,shot,full:true});
      const popup=showModal(<ModalRoot bAllowFullSize onCancel={()=>popup.Close()}>
        <DialogButton onClick={()=>popup.Close()} style={{padding:0}}>
          <img alt={duration(ms)} style={{maxHeight:"76vh",maxWidth:"86vw",display:"block"}} src={url}/>
        </DialogButton>
      </ModalRoot>);
    } catch(e){problem(e);}
  };
  return <Action click={()=>void enlarge()} disabled={!img || img==="error"}>
    <span style={{width:"100%"}}>
      {img && img!=="error" && <img alt={duration(ms)} src={img} style={{width:"100%",display:"block",marginBottom:6,borderRadius:3}}/>}
      <FaCamera/> {duration(ms)} · {img==="error"?t("Brak podglądu","No preview"):t("Powiększ","Enlarge")}
    </span>
  </Action>;
}

function Reader({id,s,back,revision}:{id:string;s:Status;back:()=>void;revision:number}){
  const [n,setN]=useState<Details>();
  const [draft,setDraft]=useState<string>();
  const [model,setModel]=useState(s.prefs.model);
  const [limit,setLimit]=useState(12);
  useEffect(()=>{
    let live=true;
    call<Details>("details",{id}).then(d=>{if(live)setN(d)}).catch(e=>{if(live)problem(e)});
    return ()=>{live=false};
  },[id,revision]);
  if(!n) return <PanelSection><Back go={back}/><Block>…</Block></PanelSection>;
  const title=n.title || date(n.created);
  const playing=s.playing===id;
  const busy=["working","recording"].includes(n.state);
  const entries=timeline(n) as ({text:string;ms:number}|{id:string;ms:number})[];
  const installed:Option[]=s.models.filter(m=>m.installed).map(m=>[m.key,m.name]);
  const chosen=installed.some(m=>m[0]===model)?model:installed[0]?.[0];
  return <>
    <PanelSection>
      <Back go={back}/>
      <Block>
        <div style={{fontSize:19,color:"white",fontWeight:600,marginBottom:7}}>{title}</div>
        {n.game || t("Bez gry","No game")}<br/>{date(n.created)} · {duration(n.duration)}
        {n.done_model && <div style={{fontSize:12,marginTop:4}}>Whisper {s.models.find(m=>m.key===n.done_model)?.name} · {n.elapsed.toFixed(1)} s</div>}
      </Block>
      {n.state!=="ready" && <Block>{message(n.error||n.state)}</Block>}
      {!!n.audio && !s.recording && <Action click={()=>void command("play",{id})}>
        {playing?<FaStop/>:<FaPlay/>}{playing?t("Zatrzymaj odsłuch","Stop playback"):t("Odsłuchaj","Play audio")}
      </Action>}
      {entries.slice(0,limit).map((part,i)=>"text" in part?
        <Row key={i}><Focusable style={{padding:"5px 0",fontSize:15,lineHeight:1.5,whiteSpace:"pre-wrap",overflowWrap:"anywhere"}}>{part.text}</Focusable></Row>:
        <Picture id={id} ms={part.ms} shot={part.id} key={part.id}/>)}
      {entries.length>limit && <Action click={()=>setLimit(x=>x+12)}>{t("Czytaj dalej","Read more")}</Action>}
    </PanelSection>
    <PanelSection title={t("Opcje notatki","Note options")}>
      {draft===undefined?<Action click={()=>setDraft(title)}><FaPen/>{t("Zmień tytuł","Rename")}</Action>:<>
        <Row><TextField label={t("Tytuł","Title")} focusOnMount value={draft} onChange={e=>setDraft(e.target.value.slice(0,96))}/></Row>
        <Action primary disabled={!draft.trim()} click={()=>void command("rename",{id,title:draft}).then(ok=>{if(ok)setDraft(undefined)})}>
          <FaCheck/>{t("Zapisz tytuł","Save title")}
        </Action>
        <Action click={()=>setDraft(undefined)}>{t("Anuluj","Cancel")}</Action></>}
      <Action click={()=>void command("pin",{id})}><FaThumbtack/>{n.pinned?t("Odepnij","Unpin"):t("Przypnij","Pin")}</Action>
      {n.audio && !busy && n.state!=="queued" && chosen && <>
        <Select label={t("Ponowna transkrypcja","Transcribe again")} value={chosen} options={installed} change={setModel}/>
        {!s.prefs.keep && <Block>{t("Po udanej transkrypcji plik audio zostanie usunięty.","Audio will be removed after successful transcription.")}</Block>}
        <Action click={()=>void command("retry",{id,model:chosen})}><FaRedo/>{t("Transkrybuj ponownie","Transcribe again")}</Action>
      </>}
      <Action danger disabled={busy} click={()=>confirm(t("Usunąć notatkę?","Delete note?"),
        t("Usuniesz też nagranie i zrzuty ekranu.","Audio and screenshots will also be deleted."),
        ()=>void command("delete",{id}).then(ok=>{if(ok)back()}))}><FaTrashAlt/>{t("Usuń","Delete")}</Action>
    </PanelSection>
  </>;
}

function Library({s,revision,read}:{s:Status;revision:number;read:(id:string)=>void}){
  const [all,setAll]=useState(false);
  const [page,setPage]=useState<Page>();
  const [offset,setOffset]=useState(0);
  const filter=all?"":s.app;
  useEffect(()=>{
    let live=true;
    call<Page>("list",{app:filter,offset}).then(p=>{if(live)setPage(p)}).catch(problem);
    return ()=>{live=false};
  },[filter,offset,revision]);
  return <PanelSection title={t("Notatki","Notes")+(page?" · "+page.total:"")}>
    {s.app && <Row><ToggleField label={t("Wszystkie gry","All games")} checked={all}
      onChange={v=>{setOffset(0);setAll(v)}}/></Row>}
    {page?.total===0 && <Block>{t("Tu pojawią się Twoje nagrania i transkrypcje.","Your recordings and transcripts will appear here.")}</Block>}
    {page?.items.map(n=><Action key={n.id} click={()=>read(n.id)}>
      <span style={{display:"flex",alignItems:"center",color:n.pinned?"#75ccff":"inherit"}}>{n.pinned?<FaThumbtack/>:<FaRegFileAlt/>}</span>
      <span style={{flex:1,minWidth:0}}>
        <div style={{fontWeight:600,fontSize:14}}>{n.title || message(n.state)}</div>
        <div style={{fontSize:12,opacity:.8,marginTop:4}}>
          {!filter && n.game && <div>{n.game}</div>}{date(n.created)} · {duration(n.duration)}
          {!!n.images && <> · <FaCamera/> {n.images}</>}
          {n.title && n.state!=="ready" && <div>{message(n.state)}</div>}
        </div>
      </span>
      <FaChevronRight size={12}/>
    </Action>)}
    {page && page.offset>0 && <Action click={()=>setOffset(page.offset-8)}>{t("Nowsze","Newer")}</Action>}
    {page && page.offset+8<page.total && <Action click={()=>setOffset(page.offset+8)}>{t("Starsze","Older")}</Action>}
  </PanelSection>;
}

function Panel(){
  const {status:s,revision,disconnected,actionPending}=useStateView();
  const [screen,setScreen]=useState("home");
  const home=()=>setScreen("home");
  if (disconnected || !s) return <PanelSection><Block>{disconnected?message("system"):"Dyktuj…"}</Block>
    <Row><ButtonItem onClick={()=>void sync()}>{t("Połącz ponownie","Reconnect")}</ButtonItem></Row></PanelSection>;
  const prefs=s.prefs;
  const ready=s.models.some(m=>m.key===prefs.model&&m.installed);
  const setting=()=>setScreen("settings");
  const rec=Boolean(s.recording);
  return <>
    {(screen==="home" || rec) && <PanelSection>
      {s.app && <Block><FaGamepad/> {s.game}</Block>}
      {rec && <Block><Meter/></Block>}
      {ready || rec ? <Action primary={!rec} danger={rec} disabled={actionPending} click={()=>void toggle(true)}>
        {rec?<FaStop/>:<FaMicrophone/>}
        <span style={{flex:1}}>{rec?t("Zatrzymaj","Stop recording"):t("Nagraj notatkę","Record note")}</span>
        {prefs.recordKey!=="off" && <span style={{border:"1px solid currentColor",padding:"2px 6px",fontSize:11,borderRadius:4}}>
          {prefs.recordKey}{prefs.hold?" · ½ s":""}</span>}
      </Action>:<Action primary click={setting}><FaDownload/>{t("Wybierz i pobierz model","Select and download a model")}</Action>}
      {rec && s.app && <Action click={()=>void command("shot")}><FaCamera/>{t("Zapisz zrzut","Take screenshot")}</Action>}
      {!rec && ready && prefs.recordKey==="off" &&
        <Block>{t("Skrót nagrywania włączysz w ustawieniach.","Enable a recording shortcut in settings.")}</Block>}
      {!!s.working && <Block>{message("working")}</Block>}
      {s.queued>0 && <Action click={()=>void command("run")}><FaPlay/>{t("Uruchom kolejkę","Process queue")} · {s.queued}</Action>}
      {screen==="home" && <Action click={setting}><FaCog/>{t("Ustawienia","Settings")}</Action>}
    </PanelSection>}
    {screen==="home"?<Library s={s} revision={revision} read={setScreen}/>:
      screen==="settings"?<Settings s={s} back={home}/>:
        <Reader id={screen} s={s} back={home} revision={revision}/>}
  </>;
}

export default definePlugin(()=>({
  name:"Dyktuj",
  titleView:<div style={{display:"flex",alignItems:"center",gap:9}}><FaMicrophone color="#65c8fb"/>Dyktuj</div>,
  icon:<FaMicrophone/>,
  content:<Panel/>,
  onDismount:connect()
}));
