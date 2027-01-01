/** Signed-in shop: token, name, and whether this is the shared demo. */

import { useEffect, useState } from "react";
import { api, token } from "../api";

const DEMO_EMAIL = "demo@shoptally.app";

/** Load the shop after sign-in. A failed /me leaves the token check as the source of truth. */
export function useSession() {
  const [authed, setAuthed] = useState(Boolean(token.get()));
  const [shopName, setShopName] = useState("");
  const [isDemo, setIsDemo] = useState(false);

  useEffect(() => {
    if (!authed) return;
    api
      .me()
      .then((s) => {
        setShopName(s.name);
        setIsDemo(s.email === DEMO_EMAIL);
      })
      .catch(() => setAuthed(Boolean(token.get())));
  }, [authed]);

  return { authed, setAuthed, shopName, isDemo };
}
