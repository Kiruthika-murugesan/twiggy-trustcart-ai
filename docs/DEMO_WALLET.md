# Demo wallet upgrade

This feature is simulated. It does not collect or transfer real money, store payment details, or change catalogue prices.

## How to use it

1. Sign in with a fresh synthetic test account.
2. Open **My demo wallet**, enter an initial amount (for example ₹500), then select **Set balance**.
3. Browse or ask Genie for food within that balance. The **Find food within balance** action uses the remaining amount as a search budget.
4. Review the live cart. If a cart costs ₹650 and you have ₹500, the app shows the ₹150 shortfall and blocks checkout. Reduce the quantity, choose a cheaper item or explicitly add more simulated credits.
5. For a ₹350 total, the review shows ₹150 remaining. Confirm the order explicitly to spend the credits.
6. Cancellation restores the simulated credits only when the existing order lifecycle permits cancellation. A delivered order cannot be cancelled.

The wallet amount is distinct from the profile's default food budget. A wallet starts disabled, and is enabled by the first top-up. Existing users and fresh official evaluation users who do not enable it retain the original checkout rules. Past orders are never charged retroactively. Do not enable the wallet on the shared judge demo account unless you intentionally want to change its checkout behavior.

## Implementation

- Authenticated GET /api/wallet returns the wallet status and balance.
- Authenticated POST /api/wallet/top-up accepts a whole positive INR amount from 1 to 100000 in an amount field. Total simulated credits are capped. No payment process is involved.
- Credits are stored on the user. Available funds are credits minus the totals of the user's wallet-charged orders that have not been cancelled. The confirmed order serves as the debit record; there is no separate refund record to double-apply.
- Server-side preview and placement both check sufficient funds. The same commerce service enforces this through the REST API, MCP and Genie. Placement still requires a fresh one-use confirmation ID, explicit chat approval, and the existing high-value confirmation where applicable.
- Top-ups invalidate outstanding previews; request a fresh preview with the updated amount.
- Wallet mutations and cancellation use the existing per-user mutation lock. As with the original in-memory confirmation/session state, deploy a single backend worker; this is not a production multi-worker payment ledger.
- The public MCP tool names and schemas remain unchanged, and no database seed or migration is required.

## Verification and deployment

Extract this ZIP into the existing project root; replace the listed files. Preserve the environment files and food image assets. Deploy both the Render API and the Vercel frontend from the new commit.

Run from the root on Windows CMD:

    python -m pytest backend\tests -q
    cd frontend
    npm run build
    node tests/wallet-ui-smoke.mjs

The development check passed 83 backend tests, excluding one existing token-audience test module because the local environment lacked Argon2 bindings. Run the full suite in the project's configured Windows virtual environment. The frontend production build and wallet, food and bonus mock UI smoke tests passed. Hosted wallet behavior remains to be verified after deployment.

Use a separate test account for hosted testing. Recheck insufficient balance, successful debit, eligible cancellation, preview invalidation and the original official evaluation smoke cases. Do not replace prior full evaluation results with the new smoke subset.
