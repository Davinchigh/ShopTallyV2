import { useEffect, useRef, useState } from "react";
import { api, token } from "./api";
import Login from "./pages/Login";
import Privacy from "./pages/Privacy";
import Reconcile from "./pages/Reconcile";
import Sell, { dropHeldSale } from "./pages/Sell";
import Stock from "./pages/Stock";
import Today from "./pages/Today";
import { Icon, Logo, TallyMark, useIntroOnce, useToast } from "./ui";

// The demo shop's sales and the sample MoMo statement are both from this day.
const DEMO_DAY = "2026-11-05";
// Set once a visitor rings up a sale in the demo, so Today then shows their sale instead of the sample day.
const SOLD_KEY = "shoptally-demo-sold";

type Tab = "today" | "sell" | "stock" | "reconcile";
const LABELS: Record<Tab, string> = { today: "Today", sell: "Sell", stock: "Stock", reconcile: "Reconcile" };
type Route = Tab | "privacy";

function routeFromHash(): Route {
  const h = window.location.hash.replace("#", "");
  return h === "privacy" || h in LABELS ? (h as Route) : "today";
}

export default function App() {
  const [authed, setAuthed] = useState(Boolean(token.get()));
  const [shopName, setShopName] = useState("");
  const [isDemo, setIsDemo] = useState(false);
  const [soldHere, setSoldHere] = useState(() => sessionStorage.getItem(SOLD_KEY) === "1");
  const [route, setRoute] = useState<Route>(routeFromHash);
  const [version, setVersion] = useState(0); // bump to refresh screens after a sale or restock
  const [toastNode, toast] = useToast();
  const intro = useIntroOnce();
  const order = Object.keys(LABELS) as Tab[];
  const activeTab = order.indexOf(route as Tab);
  const prevTab = useRef(activeTab);
  const dir = activeTab >= prevTab.current ? 1 : -1;
  useEffect(() => { prevTab.current = activeTab; }, [activeTab]);

  useEffect(() => {
    const onHash = () => { setRoute(routeFromHash()); window.scrollTo(0, 0); };
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  useEffect(() => {
    if (!authed) return;
    api.me()
      .then((s) => { setShopName(s.name); setIsDemo(s.email === "demo@shoptally.app"); })
      .catch(() => setAuthed(Boolean(token.get())));
  }, [authed]);

  function markSold(sold: boolean) {
    if (sold) sessionStorage.setItem(SOLD_KEY, "1");
    else sessionStorage.removeItem(SOLD_KEY);
    setSoldHere(sold);
  }

  const back = () => { window.location.hash = authed ? "today" : ""; };
  if (route === "privacy") return <Privacy onBack={back} />;
  if (!authed) return <Login onDone={() => { markSold(false); setAuthed(true); window.location.hash = "today"; }} />;

  const tab: Tab = route as Tab;
  const go = (t: Tab) => { window.location.hash = t; };
  const changed = () => setVersion((v) => v + 1);
  const signOut = () => { token.clear(); dropHeldSale(); setAuthed(false); window.location.hash = ""; };

  return (
    <div className={`shop${tab === "sell" ? " selling" : ""}`}>
      <a className="skip" href="#main" onClick={(e) => { e.preventDefault(); document.getElementById("main")?.focus(); }}>Skip to content</a>
      <nav className="rail" aria-label="Main">
        <TallyMark still />
        {order.map((t) => (
          <button key={t} aria-current={tab === t ? "page" : undefined} onClick={() => go(t)}><Icon name={t} />{LABELS[t]}</button>
        ))}
        <button className="leave" onClick={signOut} title={shopName ? `Sign out of ${shopName}` : undefined}><Icon name="out" />Sign out</button>
      </nav>

      {tab === "sell" ? (
        <main id="main" tabIndex={-1} className="sell"><Sell shopName={shopName} isDemo={isDemo} onSold={() => { changed(); if (isDemo) markSold(true); }} /></main>
      ) : (
        <main id="main" tabIndex={-1} className="page">
          <div className={`app${tab === "today" ? " has-cta" : ""}`}>
            <header className="masthead">
              <span className="logo-wrap"><Logo intro={intro} /></span>
              {isDemo && <span className="chip-demo" title="Made-up products and sales for trying the app">Demo shop</span>}
              <button className="icon-btn" aria-label={shopName ? `Sign out of ${shopName}` : "Sign out"} onClick={signOut}><Icon name="out" /></button>
            </header>
            <div key={tab} className="view" style={{ ["--dir" as string]: dir }}>
              {tab === "today" && <Today key={`${version}-${isDemo}-${soldHere}`} shopName={shopName} initialDay={isDemo && !soldHere ? DEMO_DAY : undefined} sampleDay={isDemo ? DEMO_DAY : undefined} onSell={() => go("sell")} />}
              {tab === "stock" && <Stock key={version} onChanged={(msg) => { changed(); toast(msg); }} />}
              {tab === "reconcile" && <Reconcile />}
            </div>
            <p className="foot"><a href="#privacy">How ShopTally uses your data</a></p>
          </div>
        </main>
      )}
      {toastNode}
    </div>
  );
}
