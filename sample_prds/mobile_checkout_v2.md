# Mobile Checkout v2

**Owner:** Maya Chen (PM)
**Eng lead:** Priya Rao
**Target release:** 2026.Q3
**Status:** Draft → for review

## 1. Why we're doing this

Our mobile checkout conversion rate has plateaued at 2.3% for the last three quarters, well below the 3.8% industry median. User research (n=42) identified three top friction points: too many form fields, no support for popular wallets (Apple Pay, Google Pay), and a confusing shipping selector. Mobile is 64% of our traffic and only 41% of our revenue — closing this gap is a board-level priority for FY2026.

**Goal:** Lift mobile checkout conversion from 2.3% → 3.2% by end of Q3.

**Non-goals:** Redesigning desktop checkout. Adding new payment networks beyond Apple Pay and Google Pay in this release.

## 2. Scope

### 2.1 Wallet support (P0, launch-blocking)

We will add Apple Pay and Google Pay as first-class payment methods in mobile checkout. Both must be available behind a feature flag and gated by a server-side allowlist for the first two weeks of rollout.

**Requirements:**

- Apple Pay token exchange via our existing payment service. The mobile team will integrate the PassKit SDK on iOS; the payment-platform team owns the backend handler for decrypting and forwarding tokens to our PSP (Stripe). Definition of done: a real Apple Pay charge from a sandbox device shows up in Stripe Dashboard within 5 seconds, with full audit trail logged in our payments-audit table.
- Google Pay equivalent on Android. Same flow but using the Google Pay API. Owned by the Android lead.
- Wallet button placement: above the existing "Pay with card" button, with a visual divider. Designs in Figma (link TBD).
- Both wallets must work in our React Native web view fallback for Android tablets.

This work depends on the payments-audit table migration completing (currently scheduled for end of Q2 — see PAY-411).

### 2.2 Form simplification (P0)

Reduce the checkout form from 14 fields to 7. Specifically:

- Combine first/last name into a single "Full name" field.
- Remove "Company" entirely from B2C checkout (it stays in B2B).
- Use the address autocomplete API (Google Places) to auto-fill city, state, and ZIP from a single address line.
- Replace the country dropdown (240 options) with a smart default based on shipping address detection.

**Definition of done for the autocomplete work:** address selection populates city/state/ZIP fields in under 200ms p95, with graceful fallback to manual entry if the Places API errors.

The mobile engineer should add a Datadog dashboard tracking field-fill time per field, before and after the change, to validate the friction reduction.

### 2.3 Shipping selector redesign (P1)

The current shipping selector is a dropdown showing all five tiers with arrival dates that don't update if the user changes their address. Redesign as a vertically stacked card list with:

- Real-time arrival date estimates (recalculated when address changes)
- Price difference vs. default highlighted (e.g. "+$5.99 for 2-day")
- Selected state with a clear checkmark and elevation

Owned by the mobile team. Must work offline (cached estimates) for the address-change case.

## 3. Tracking & rollout

- Add a new event `checkout.wallet_method_selected` with properties `{method, position, abandoned}`.
- Update the existing `checkout.completed` event schema to include `payment_method_type`.
- Feature flag rollout plan: 1% → 10% → 50% → 100% over 4 weeks. SRE to set up monitoring alerts on conversion rate per cohort.
- Write a runbook for the on-call team covering wallet-specific failure modes (token expired, decryption failure, PSP timeout).

## 4. Out of scope (for clarity)

- Subscription/recurring payment changes
- Gift cards
- BNPL (Klarna/Affirm) — planned for v3
- Localized checkout flows for new markets

## 5. Open questions

- Do we need legal sign-off on the wallet UX for PCI compliance? (Action: Maya to check with legal by 6/15)
- Is the address autocomplete API budget approved? (Costs ~$0.017 per 1000 requests; estimated $4K/month at our volume)
