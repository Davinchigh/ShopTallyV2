/** Error monitoring with Sentry. Off unless VITE_SENTRY_DSN is set at build time.
 *
 * Only crashes are reported: no session replay, no IP or user details, no request or response
 * bodies (they can hold a customer's MoMo number), no cookies.
 */
import * as Sentry from "@sentry/react";

const dsn = import.meta.env.VITE_SENTRY_DSN as string | undefined;
const TERMS = ["forwarded", "-ip", "remote-", "via", "-user", "phone", "msisdn", "mobile"];

export const monitoring = Boolean(dsn);

if (dsn) {
  Sentry.init({
    dsn,
    environment: import.meta.env.MODE,
    dataCollection: {
      userInfo: false,
      cookies: false,
      httpHeaders: { request: { deny: TERMS }, response: { deny: TERMS } },
      httpBodies: [],
      urlQueryParams: { deny: TERMS },
      genAI: { inputs: false, outputs: false },
      databaseQueryData: false,
      graphQL: { document: false, variables: false },
    },
  });
}

/** React 19 root error hooks; plain no-ops when monitoring is off. */
export const rootErrorHandlers = dsn
  ? {
      onUncaughtError: Sentry.reactErrorHandler(),
      onCaughtError: Sentry.reactErrorHandler(),
      onRecoverableError: Sentry.reactErrorHandler(),
    }
  : {};
