import React, {useEffect, useRef, useState} from "react";
import Modal from "./Modal.jsx";
import Button from "./Button.jsx";
import {api, API_BASE_URL} from "../api/client.js";

const field = "block w-full rounded border border-border px-2 py-2 bg-surface text-sm";
const sum = xs => xs.some(x => x == null) ? "—" : xs.reduce((a,b)=>a+b,0).toLocaleString("ru-RU",{maximumFractionDigits:3});
const today = () => new Date(Date.now()-new Date().getTimezoneOffset()*60000).toISOString().slice(0,10);

export default function DeferralRequests({onClose}) {
  const [data,setData]=useState(null), [error,setError]=useState("");
  const [selected,setSelected]=useState([]), [query,setQuery]=useState("");
  const [group,setGroup]=useState(""), [forest,setForest]=useState("");
  const [busy,setBusy]=useState(false), lock=useRef(false);
  const [form,setForm]=useState({issued:today(),until:"",other:"",director:"",forester:""});
  const [config,setConfig]=useState(null), [editing,setEditing]=useState(false);
  const [draft,setDraft]=useState({});
  const load=async()=>{
    const d=await api.get("/otsrochka/requests/list");
    setData(d);
    setForm(f=>({...f,forester:d.forester||"",director:d.director||""}));
    setSelected([]);setForest("");setEditing(false);
  };
  useEffect(()=>{
    api.get("/otsrochka/requests/settings").then(c=>{
      setConfig(c);setDraft(c.values);
      if(Object.values(c.values).some(v=>!v))setEditing(true);
      else return load();
    }).catch(e=>{setError(e.message);setEditing(true);});
  },[]);
  const save=async()=>{
    setBusy(true);setError("");
    try{
      const values=await api.put("/otsrochka/requests/settings",draft);
      setConfig({...config,values});
      await load();
    }catch(e){setError(e.message);}
    finally{setBusy(false);}
  };
  const plots=data?.plots||[];
  const rows=plots.filter(p=>(!group||group===p.group)&&(!forest||forest===data.forest)&&
    query.trim().toLowerCase().split(/\s+/).every(q=>[p.ticket,p.nazvanie,...p.lines.flatMap(l=>[l.q,l.v,l.cut])].some(v=>String(v??"").toLowerCase().includes(q))));
  const picked=plots.filter(p=>selected.includes(p.id));
  const warnings=picked.filter(p=>p.warnings.length);
  const change=k=>e=>setForm({...form,[k]:e.target.value});
  const [file,setFile]=useState(null);
  const [confirmed,setConfirmed]=useState(false);
  const missing=!picked.length?"Выберите делянки галочками":!form.issued?"Укажите дату заявления":
    !form.until?"Заполните поле «Отсрочка до»":!form.director.trim()||!form.forester.trim()?"Заполните ФИО директора и лесничего":"";
  useEffect(()=>{setFile(null);setError("");setConfirmed(false);},[form,selected]);
  useEffect(()=>()=>{if(file)URL.revokeObjectURL(file.url);},[file]);
  const download=async()=>{
    if(lock.current||!picked.length)return;
    if(warnings.length&&!confirmed){setConfirmed(true);return;}
    lock.current=true;
    setBusy(true);
    setError("");
    try{
      const res=await fetch(API_BASE_URL+"/otsrochka/requests/export",{
        method:"POST",headers:{"Content-Type":"application/json",Authorization:"Bearer "+localStorage.getItem("lesovod_token")},
        body:JSON.stringify({...form,other:form.other||null,ids:selected,fingerprint:data.fingerprint})
      });
      if(!res.ok){
        const msg=(await res.json().catch(()=>({}))).detail;
        if(res.status===401)throw new Error("Войдите в систему повторно.");
        throw new Error(typeof msg==="string"?msg:"Ошибка "+res.status+". Не удалось сформировать файл.");
      }
      const blob=await res.blob();
      const bytes=new Uint8Array(await blob.slice(0,4).arrayBuffer());
      if(bytes.join(",")!=="80,75,3,4")throw new Error("Сервер не вернул файл Excel. Обновите страницу.");
      const a=document.createElement("a");
      a.href=URL.createObjectURL(blob);
      a.download="Заявления_"+form.issued+".xlsx";
      setFile({url:a.href,name:a.download});
      document.body.appendChild(a);
      a.click();
      a.remove();
    }catch(e){setError(e instanceof TypeError?"Нет ответа от сервера. Проверьте соединение.":e.message);}
    finally{setBusy(false);lock.current=false;}
  };
  return <Modal open title="Заявки на отсрочку" size="xl" onClose={onClose}
    footer={<div className="w-full space-y-2 text-sm">
      {error&&<div role="alert" className="text-error font-bold">{error}</div>}
      {data&&!editing&&!error&&<div role="status">
        {busy?"Формируем заявление…":missing|| (file?
          <a className="underline text-pine font-bold" href={file.url} download={file.name}>Файл готов. Если загрузка не началась, нажмите здесь</a>
          :confirmed?"Есть неполные данные. Пропуски и неполные итоги останутся пустыми.":"")}
      </div>}
      <div className="flex items-center justify-end gap-2 flex-wrap">
        {data&&!editing&&<strong className="mr-auto">Выбрано {picked.length} · БТ {picked.filter(p=>p.group==="БТ").length} · ХТ {picked.filter(p=>p.group==="ХТ").length}</strong>}
        <Button onClick={onClose}>Закрыть</Button>
        {data&&!editing&&<Button variant="primary" loading={busy} disabled={!!missing||busy} onClick={download}>{confirmed&&!file?"Скачать с пропусками":"Скачать XLSX"}</Button>}
      </div>
    </div>}>
    {!data&&!error&&!editing&&"Загрузка…"}
    {config&&editing&&<div className="space-y-4 text-sm">
      <strong>Настройки заявления</strong>
      <p>Общие реквизиты для последующих заявлений. Сохранение сбросит выбор делянок.</p>
      {!config.admin&&<p>Лесхоз и лесничество выбирает администратор. Вы можете изменить подписантов.</p>}
      <div className="grid gap-3 md:grid-cols-2">
        <label>Лесхоз<select className={field} disabled={!config.admin} value={draft.org} onChange={e=>setDraft({...draft,org:e.target.value,forest:""})}>
          <option value="">Выберите лесхоз</option>{[...new Set(config.admin?config.choices.map(a=>a[0]):[draft.org])].filter(Boolean).map(x=><option key={x}>{x}</option>)}
        </select></label>
        <label>Лесничество<select className={field} disabled={!config.admin} value={draft.forest} onChange={e=>setDraft({...draft,forest:e.target.value})}>
          <option value="">Выберите лесничество</option>{(config.admin?config.choices.filter(a=>a[0]===draft.org).map(a=>a[1]):[draft.forest]).filter(Boolean).map(x=><option key={x}>{x}</option>)}
        </select></label>
        {[["director","Директор, ФИО"],["forester","Лесничий, ФИО"]].map(([k,label])=><label key={k}>{label}<input className={field} maxLength={100} value={draft[k]} onChange={e=>setDraft({...draft,[k]:e.target.value})}/></label>)}
      </div>
      {config.admin&&!config.choices.length&&<p>Нет делянок с заполненными лесхозом и лесничеством. Проверьте данные МДО и профиль лесничего.</p>}
      <Button variant="primary" loading={busy} disabled={Object.values(draft).some(v=>!v.trim())} onClick={save}>Сохранить и открыть список</Button>
      {data&&<Button onClick={()=>{setEditing(false);setError("");}}>Отмена</Button>}
    </div>}
    {data&&!editing&&<fieldset disabled={busy} className="min-w-0 space-y-3 text-sm">
      <Button onClick={()=>{setDraft(config.values);setEditing(true);setError("");}}>Настройки заявления</Button>
      <p><b>{data.org} · {data.forest}</b> — активные делянки без акта. Формирование заявления не продлевает сроки.</p>
      {!!data.excluded&&<p>Не показано вне подтверждённых границ лесхоза или лесничества: {data.excluded}.</p>}
      <div className="grid gap-2 md:grid-cols-3">
        <input className={field} placeholder="Квартал, выдел, лесосека, билет" value={query} onChange={e=>setQuery(e.target.value)}/>
        <select className={field} aria-label="Лесничество" value={forest} onChange={e=>setForest(e.target.value)}><option value="">Все доступные лесничества</option><option>{data.forest}</option></select>
        <select className={field} aria-label="Хозсекция" value={group} onChange={e=>setGroup(e.target.value)}><option value="">Все хозсекции</option><option value="БТ">Бюджет</option><option value="ХТ">Хозрасчёт</option></select>
      </div>
      <div className="flex gap-2 items-center flex-wrap">
        <Button onClick={()=>setSelected([...new Set([...selected,...rows.filter(p=>p.group).map(p=>p.id)])])}>Выбрать результаты ({rows.filter(p=>p.group).length})</Button>
        <Button onClick={()=>setSelected([])}>Снять выбор</Button>
        <span>Без хозсекции выбор недоступен. Прочерк означает неполные данные.</span>
      </div>
      <div className="overflow-auto border border-border rounded max-h-72">
        <table className="w-full text-left text-xs"><thead className="sticky top-0 bg-surface"><tr>{["Билет","Кв. / выд. / лесосека","Тип","Заготовка до","Вывозка до","Остаток, м³","Га","Отсрочек"].map(h=><th key={h} className="p-2">{h}</th>)}</tr></thead>
        <tbody>{rows.map(p=><tr key={p.id} className={"border-t border-border "+(selected.includes(p.id)?"bg-mint-soft":"")}>
          <td className="p-2"><label><input type="checkbox" disabled={!p.group} checked={selected.includes(p.id)} onChange={e=>setSelected(e.target.checked?[...selected,p.id]:selected.filter(id=>id!==p.id))}/> {p.ticket||p.nazvanie||"Без номера"}</label></td>
          <td>{p.lines.map(l=><div key={l.item}>{l.q||"—"} / {l.v||"—"} / {l.cut||"—"}</div>)}</td>
          <td>{p.group||"Не указан"}</td><td>{p.harvest||"—"}</td><td>{p.transport||"—"}</td>
          <td title="Деловая / дрова / хворост">{sum(p.lines.flatMap(l=>l.rest))}<div>{[0,1,2].map(i=>sum(p.lines.map(l=>l.rest[i]))).join(" / ")}</div></td>
          <td>{sum(p.lines.map(l=>l.area))}</td><td>{p.previous}</td></tr>)}</tbody></table>
        {!rows.length&&<p className="p-3">Нет подходящих делянок</p>}
      </div>
      <p>Остаток по МДО и учёту заготовки. Под итогом — деловая / дрова / хворост. Проверьте вывозку отдельно.</p>
      <div className="grid gap-3 md:grid-cols-3">
        {[["issued","Дата заявления"],["until","Отсрочка до"],["other","ХТ до (если отличается)"],["director","Директор, ФИО"],["forester","Лесничий, ФИО"]].map(([k,label],i)=>
          <label key={k}>{label}<input maxLength={100} className={field} type={i<3?"date":"text"} value={form[k]} onChange={change(k)}/></label>)}
      </div>
      {!!warnings.length&&<div className="rounded bg-amber-50 text-amber-900 p-3"><b>Проверьте перед скачиванием</b>{warnings.map(p=><p key={p.id}>{p.ticket||p.nazvanie} — {p.warnings.join("; ")}</p>)}<p>Неполные итоги не рассчитываются.</p></div>}
    </fieldset>}
  </Modal>;
}
