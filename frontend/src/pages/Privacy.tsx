/** Privacy notice: what ShopTally stores, and what it does not. */

import { Logo } from "../components/ui";

/** The privacy page. */
export default function Privacy({ onBack }: { onBack: () => void }) {
  return (
    <div className="auth">
      <section className="hero">
        <Logo />
        <h1>How ShopTally uses your data</h1>
        <p>Last updated 5 December 2026</p>
      </section>
      <article className="prose">
        <p>ShopTally is a portfolio project built by Benedict Frimpong Boateng. It helps a small shop record sales, track stock and check MoMo payments. This page says what it keeps and why.</p>

        <h2>What is stored</h2>
        <ul>
          <li><b>Your account:</b> shop name, email address, and your password as a one-way bcrypt hash. The password itself is never stored.</li>
          <li><b>Your shop:</b> the products, prices and stock levels you enter, and each sale: items, amount, cash or MoMo, the time, and the MoMo transaction ID or customer phone number if you type one in.</li>
        </ul>

        <h2>MoMo prompts</h2>
        <p>When a cashier sends a MoMo prompt, ShopTally passes the customer's phone number, its network, the amount and the shop's email address to Paystack, the payment company that asks the network to charge it. Paystack handles the payment under its own privacy policy. ShopTally keeps the number with the sale so the shop can match it later. The demo shop never contacts Paystack: its prompts are simulated, no money moves and only a masked form of the number is kept (such as 024 xxx 0234).</p>

        <h2>Error reports</h2>
        <p>If something in ShopTally crashes, a short technical report goes to Sentry, the service we use to find and fix bugs. It says what broke, where in the code, which page or API address was involved, and the browser or system type. Sentry may also note the rough country and city the report came from. It does not store your IP address. It leaves out what you typed, request contents and your sign-in details, and any phone number in it is blanked out before it is sent.</p>

        <h2>What is not stored</h2>
        <ul>
          <li><b>MoMo statements:</b> a statement you upload is read once to match payments and then thrown away. Nothing from it is saved.</li>
          <li><b>Cookies and tracking:</b> ShopTally sets no cookies and uses no analytics or advertising trackers. Your sign-in token is kept in your browser's local storage so you stay signed in; signing out deletes it. Because nothing optional is stored, there is no cookie banner.</li>
        </ul>

        <h2>Why it is kept</h2>
        <p>Only to run the app for you: show your sales and stock, and match payments. It is never sold or shared for marketing.</p>

        <h2>The demo shop</h2>
        <p>The demo shop is shared and its products and sales are made up. Please don't type real customer names, phone numbers or payment details into it. When someone walks in after it has been left alone for half an hour, any changes are cleared and it goes back to the sample day.</p>

        <h2>Product pictures</h2>
        <p>The demo shop's product pictures were drawn for ShopTally. They show no real logos or packaging. Brand names are used only to name the made-up products, and their owners don't endorse this demo.</p>

        <h2>Your rights</h2>
        <p>Under Ghana's Data Protection Act, 2012 (Act 843) you can ask what is held about you, ask for it to be corrected, or ask for your shop and everything in it to be deleted. Contact the developer through the details on <a href="https://benedict-frimpong-boateng.vercel.app">benedict-frimpong-boateng.vercel.app</a>. You can also complain to Ghana's Data Protection Commission at <a href="https://dataprotection.org.gh">dataprotection.org.gh</a>.</p>

        <button className="btn dark" onClick={onBack}>Back to ShopTally</button>
      </article>
    </div>
  );
}
