"use client";

import { useEffect, useState } from "react";

export default function Demo() {
  const [state, setState] = useState("initial");
  const [ready, setReady] = useState(false);
  useEffect(() => {
    document.title = "QA Lab - synthetic login";
    const devices = navigator.mediaDevices as MediaDevices & {
      setCaptureHandleConfig?: (config: object) => void;
    };
    if (!devices?.setCaptureHandleConfig) return;
    devices.setCaptureHandleConfig({ exposeOrigin: true, handle: "qa-login:" + state,
      permittedOrigins: [location.origin] });
    setReady(true);
  }, [state]);

  return <main className="mx-auto max-w-4xl p-6">
    <small>SYNTHETIC QA LAB</small>
    <h1 className="my-3 text-3xl font-bold">Account lockout simulator</h1>
    <p>Choose a test state. Return to the dashboard and share only this tab.</p>
    <div className="my-5 flex flex-wrap gap-2">
      {Object.entries({initial: "Reset", four: "Four failures", five: "Fifth failure", defect: "Simulate defect"}).map(([key, label]) =>
        <button key={key} aria-pressed={key === state} onClick={() => setState(key)}
          className="rounded-lg border border-teal-700 px-4 py-2 aria-pressed:bg-teal-700 aria-pressed:text-white">{label}</button>)}
    </div>
    <img src={"/api/v1/live/demo/" + state} alt={"Synthetic login screen, state " + state} width="800" height="400" />
    <p className="mt-3 text-sm">{ready ? "Ready to share with the local dashboard." : "A compatible Chromium browser is required for sharing."}</p>
  </main>;
}
