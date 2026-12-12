import { useEffect, useState } from "react";
import { serverStatus } from "../api";

const KEEP_ALIVE_MS = 8 * 60 * 1000;

// Top-of-page notice while a sleeping free-tier server wakes up
export default function ServerBanner() {
  const [status, setStatus] = useState(serverStatus.get());

  useEffect(() => {
    const unsubscribe = serverStatus.subscribe(setStatus);
    serverStatus.wake(); // start waking the server as soon as the page opens, before the user clicks anything
    // While this tab stays open, keep the server from falling asleep mid-session
    const timer = setInterval(() => {
      if (document.visibilityState === "visible") serverStatus.wake();
    }, KEEP_ALIVE_MS);
    return () => {
      unsubscribe();
      clearInterval(timer);
    };
  }, []);

  if (status === "waking") {
    return (
      <div className="server-banner" role="status">
        Waking up the server... free hosting puts it to sleep when nobody is using it. This can take up to a minute.
      </div>
    );
  }
  if (status === "down") {
    return (
      <div className="server-banner down" role="alert">
        The server is not responding right now. Please wait a minute and refresh the page.
      </div>
    );
  }
  return null;
}
