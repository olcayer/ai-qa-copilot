"use client";

import { useEffect, useRef, useState } from "react";

const questions = { next: "What should I test next?", defect: "What looks wrong?", boundary: "Which boundary should I check?" };
const errors: Record<string, string> = {
  provider_unavailable: "EURI could not answer. No automatic retry.",
  cooldown: "Wait five seconds before another request.",
  session_limit: "Session allowance used.", shared_limit: "Local ten-minute allowance used.",
  disabled: "Live EURI requests are disabled.", busy: "A request is already running."
};
type HandleTrack = MediaStreamTrack & {
  getCaptureHandle?: () => { origin: string; handle: string } | null;
};
type Advice = {attempts: number | null; status: string | null; classification: string; reason: string; next: string};
const button = "rounded-lg border border-teal-700 bg-white px-4 py-2 text-sm font-semibold text-teal-900 disabled:cursor-not-allowed disabled:opacity-50";
const primary = "rounded-lg bg-teal-700 px-4 py-2 text-sm font-semibold text-white disabled:cursor-not-allowed disabled:opacity-50";

function identify(track: HandleTrack) {
  const h = track.getCaptureHandle?.();
  if (track.readyState !== "live" || track.getSettings().displaySurface !== "browser" ||
      h?.origin !== location.origin || !/^qa-login:(initial|four|five|defect)$/.test(h.handle)) return "";
  return h.handle.split(":")[1];
}

export default function LiveAssistant() {
  const socket = useRef<WebSocket | null>(null);
  const screen = useRef<MediaStream | null>(null);
  const microphone = useRef<MediaStream | null>(null);
  const player = useRef<HTMLAudioElement | null>(null);
  const video = useRef<HTMLVideoElement | null>(null);
  const timer = useRef<number>(0);
  const [consent, consentTo] = useState(false);
  const [phase, setPhase] = useState("Offline");
  const [seconds, setSeconds] = useState(0);
  const [remaining, setRemaining] = useState(0);
  const [enabled, enable] = useState(false);
  const [voice, enableVoice] = useState(false);
  const [recording, record] = useState(false);
  const [clip, setClip] = useState("");
  const [speech, setSpeech] = useState("");
  const [state, change] = useState("");
  const [preview, ready] = useState(false);
  const [question, choose] = useState("next");
  const [message, notify] = useState("");
  const [busy, wait] = useState(false);
  const [answer, show] = useState<Advice>();
  const active = phase === "Connected";
  const blocked = !enabled || busy || remaining < 1 || recording;

  function unshare() {
    screen.current?.getTracks().forEach(t => t.stop());
    screen.current = null;
    if (video.current) video.current.srcObject = null;
    change(""); ready(false);
  }

  function discard() {
    microphone.current?.getTracks().forEach(t => t.stop());
    microphone.current = null;
    setClip(""); record(false);
  }

  function end(reason = "") {
    const ws = socket.current;
    socket.current = null;
    if (ws?.readyState === WebSocket.OPEN) ws.send(JSON.stringify({type: "stop"}));
    ws?.close();
    window.clearInterval(timer.current);
    unshare(); discard(); player.current?.pause();
    setSpeech(""); show(undefined); notify(reason); setPhase("Offline");
    enable(false); enableVoice(false); wait(false); consentTo(false); choose("next");
  }

  useEffect(() => {
    const leave = () => end();
    window.addEventListener("pagehide", leave);
    return () => { window.removeEventListener("pagehide", leave); leave(); };
  }, []);

  function start() {
    if (!consent || socket.current) return;
    notify(""); setPhase("Connecting");
    const endpoint = process.env.NEXT_PUBLIC_PROXY_WS === "1"
      ? new URL("/api/v1/live/ws", window.location.origin.replace(/^http/, "ws"))
      : "ws://127.0.0.1:8000/api/v1/live/ws";
    const ws = new WebSocket(endpoint);
    socket.current = ws;
    ws.onopen = () => { if (socket.current === ws) ws.send("start"); };
    ws.onclose = e => {
      if (socket.current === ws) end(e.code === 4001 ? "Session expired." : "Disconnected. Check FastAPI and Redis.");
    };
    ws.onmessage = event => {
      if (socket.current !== ws) return;
      const data = JSON.parse(event.data);
      if (data.type === "started") {
        setPhase("Connected"); enable(data.enabled); enableVoice(data.voice);
        setSeconds(data.seconds); setRemaining(data.remaining);
        const until = Date.now() + data.seconds * 1000;
        timer.current = window.setInterval(() => {
          const left = Math.ceil((until - Date.now()) / 1000);
          if (left <= 0) end("Session expired.");
          else setSeconds(left);
        }, 1000);
      } else if (data.type === "working") setRemaining(data.remaining);
      else {
        wait(false);
        if (data.type === "error") notify(errors[data.code] || "Request failed.");
        if (data.type === "guidance") show(data.result);
        if (data.type === "command") {
          if (data.question) choose(data.question);
          notify(data.question ? "Voice command selected. Review before analysis." : "Unrecognized command. Choose a listed question.");
        }
        if (data.type === "speech") setSpeech("data:audio/wav;base64," + data.audio);
      }
    };
  }

  function send(body: object) {
    if (blocked || socket.current?.readyState !== WebSocket.OPEN) return;
    wait(true); notify("");
    socket.current.send(JSON.stringify({...body, confirm: true}));
  }

  async function share() {
    const session = socket.current;
    try {
      const stream = await navigator.mediaDevices.getDisplayMedia({ video: true, audio: false });
      if (!session || session !== socket.current || screen.current) {
        stream.getTracks().forEach(t => t.stop()); return;
      }
      screen.current = stream;
      const track = stream.getVideoTracks()[0] as HandleTrack;
      const refresh = () => {
        if (screen.current !== stream) return;
        const id = identify(track);
        if (!id) { unshare(); notify("Only the QA Lab demo tab is allowed. Use a compatible Chromium browser."); return; }
        change(id); ready(false); notify("");
        if (video.current) video.current.srcObject = stream;
      };
      track.onended = () => { if (screen.current === stream) unshare(); };
      track.addEventListener("capturehandlechange", refresh);
      refresh();
    } catch { if (socket.current === session) { unshare(); notify("Screen sharing denied or unavailable. Nothing was sent."); } }
  }

  function analyse() {
    const track = screen.current?.getVideoTracks()[0];
    if (!track || !preview || identify(track) !== state) {
      unshare(); notify("Demo changed. Share again to confirm."); return;
    }
    show(undefined); setSpeech("");
    send({type: "analyse", state, question});
  }

  async function captureVoice() {
    const session = socket.current;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true, video: false });
      if (!session || session !== socket.current || microphone.current) {
        stream.getTracks().forEach(t => t.stop()); return;
      }
      microphone.current = stream;
      const recorder = new MediaRecorder(stream, {mimeType: "audio/webm", audioBitsPerSecond: 48000});
      recorder.ondataavailable = event => {
        if (microphone.current !== stream) return;
        stream.getTracks().forEach(t => t.stop()); record(false);
        if (!event.data.size || event.data.size > 96000) { discard(); notify("Clip unavailable or too large."); return; }
        const reader = new FileReader();
        reader.onload = () => { if (microphone.current === stream) setClip(String(reader.result)); };
        reader.readAsDataURL(event.data);
      };
      recorder.onerror = () => { if (microphone.current === stream) { discard(); notify("Recording failed."); } };
      recorder.start(); record(true);
      window.setTimeout(() => { if (recorder.state === "recording") recorder.stop(); }, 4000);
    } catch { if (socket.current === session) { discard(); notify("Microphone denied or unavailable."); } }
  }

  return <div className="panel mt-6 p-6">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <h2 className="text-xl font-bold">Live QA Assistant</h2>
      <strong className="rounded-md bg-slate-100 px-3 py-2 text-sm">{phase}{active && " · " + seconds + "s · " + remaining + " calls left"}</strong>
    </div>
    <p className="my-3 text-sm">Account lockout lab · Five minutes, six EURI calls per session. Wait five seconds between calls. Shared limit of 12 per ten minutes. Review only synthetic data.</p>
    <a className="font-semibold text-teal-800 underline" href="/demo" target="_blank" rel="noopener">Open synthetic QA Lab</a>
    {!active ? <div className="mt-4 flex flex-wrap items-center gap-4">
      <label className="flex items-center gap-2"><input className="m-0 size-4" type="checkbox" checked={consent} onChange={e => consentTo(e.target.checked)} />
        I consent to a local session and will share only the demo tab and scripted speech.</label>
      <button className={primary} disabled={!consent || phase !== "Offline"} onClick={start}>Start session</button>
    </div> : <>
      <div className="mt-4 flex flex-wrap gap-3">
        <button className={button} onClick={state ? unshare : share}>{state ? "Stop sharing" : "Share demo tab"}</button>
        <button className="rounded-lg bg-red-800 px-4 py-2 font-semibold text-white" onClick={() => end()}>Stop session</button>
      </div>
      {!enabled && <p className="my-3 text-amber-900">Local preview only. EURI live requests are disabled.</p>}
      <div className={state ? "my-4 grid gap-4 md:grid-cols-2" : "hidden"}>
        <div><strong className="text-red-800">Sharing locally · Tab preview</strong>
          <video autoPlay muted playsInline ref={video} className="mt-2 w-full rounded-lg" /></div>
        <div><strong>Only this demo image goes to EURI</strong>
          {state && <img key={state} src={"/api/v1/live/demo/" + state} onLoad={() => ready(true)} alt="Exact synthetic image for review" />}</div>
      </div>
      <label className="mt-4 block">Testing question
        <select value={question} disabled={busy} onChange={e => choose(e.target.value)}>
          {Object.entries(questions).map(([key, q]) => <option key={key} value={key}>{q}</option>)}
        </select>
      </label>
      <button className={primary + " mt-4"} disabled={blocked || !state || !preview} onClick={analyse}>Confirm image and analyse · 1 call</button>
      {voice && <div className="mt-5 rounded-xl bg-slate-50 p-4">
        <p className="mb-2 text-sm">Read only one listed question aloud in a quiet room. Listen before sending.</p>
        {!recording && !clip && <button className={button} disabled={blocked} onClick={captureVoice}>Record question · 4s</button>}
        {recording && <strong className="text-red-800">Microphone on · Recording locally </strong>}
        {clip && <><audio controls src={clip} /><button className={button} disabled={blocked} onClick={() => {
          send({type:"voice", clip:clip.split(",")[1]}); discard();
        }}>Send clip to EURI · 1 call</button></>}
        {(recording || clip) && <button className={button} onClick={discard}>Discard and mute</button>}
      </div>}
      {busy && <p>Waiting for EURI...</p>}
      {answer && <div className="mt-5 space-y-2 rounded-xl bg-teal-50 p-4">
        <h3 className="font-bold">AI guidance · Last confirmed image</h3>
        <p className="font-semibold">{answer.classification}</p>
        <p>Failed attempts {answer.attempts ?? "unknown"} &middot; Status {answer.status ?? "unknown"}</p>
        <p>{answer.reason}</p>
        <p>Next check · {answer.next}</p>
        {voice && <button className={button} disabled={blocked} onClick={() => send({type:"speak"})}>Read next check via EURI · 1 call</button>}
        {speech && <audio ref={player} controls src={speech} />}
      </div>}
    </>}
    {message && <p className="mt-3 text-amber-900" role="alert">{message}</p>}
  </div>;
}
