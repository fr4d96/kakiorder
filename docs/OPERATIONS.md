# Day-to-day operations

## Publish and share

1. Sign in, open **Menu**, and choose a date. Use the fixed Add a dish action, or open Menu tools to import the included CSV format. Review descriptions, photos, prices and total portions.
2. Check the order deadline and publish the menu. For pre-orders, Monday's menu with "The day before at 20:00" stops taking orders on Sunday at 8 pm; set your kitchen-wide default in More > Kitchen & payment settings and change any single date in Menu. A copied menu starts unpublished. A CSV import appends dishes; it does not replace an existing menu or automatically change its publication status. Unpublish first when making substantial changes to a live menu.
3. In **More > Kitchen & payment settings**, review your business name, location and pickup instructions. Enable payment at pickup and/or configure your merchant QR. Only upload a QR issued for your business. A QR upload is an image upload, not automated merchant-identity or QR-content verification: test it in the actual wallet before use.
4. Use **Share menu** to copy the ordering link or download its QR. Confirm the link works from another device using mobile data. Localhost and private network URLs do not work for the general public.

Customers see one menu and cannot pick dates: the ordering link opens the first published menu from tomorrow onward whose deadline has not passed (on Sunday before 8 pm that is Monday's; after 8 pm, Tuesday's if you have published it). Today's menu is never shown to customers; if nothing is open they see tomorrow's menu as closed or not yet published. Use the owner's Preview menu to check any date. Menu dates, cutoffs and timestamps use Asia/Kuala_Lumpur. Future pickup times are conveyed through your own pickup instructions; the app does not allocate timeslots or enforce opening hours beyond the daily ordering cutoff.

## Stock and changes

A placed order reserves its portions immediately, including unpaid pickup orders. Remaining portions equal the day's total portions minus portions in non-cancelled orders. Concurrent requests reserve stock in one database write transaction. An item cannot be reduced below its already reserved quantity. Changes to a dish's price or name do not rewrite existing order-line snapshots.

An unclaimed QR order expires after 30 minutes and releases its portions when the app next checks orders. There is no separate background scheduler. Pending payment claims and paid orders never auto-expire. Rejecting a payment claim starts a new 30-minute window for the customer to correct it.

Unpaid pickup orders do not expire automatically. Review and cancel no-shows yourself. Cancellation is blocked for paid orders and pending payment claims: investigate any payment first. No cancellation action issues a refund.

The server calculates current prices at checkout. A cart is not a price reservation; the created receipt is the authoritative order total. The app never automatically debits the customer.

## Verify payment

Ask the customer to pay the exact total to the registered merchant displayed on the receipt. Customers should compare the merchant name shown in their wallet with your expected payee before paying.

For each payment claim, check your actual merchant app or bank statement. Verify the successful credited transaction, exact amount, correct payee and transaction reference. Enter the verified reference, confirm that the statement was checked and save the review. The screenshot alone is not proof. The system records who confirmed the order through that business's authenticated session and labels the confirmation as manual; it does not independently verify the bank record.

For pickup payments, record a unique collection or transaction reference only after receiving payment. QR orders must be marked paid before preparation starts. Pickup orders may be prepared before collection, but all orders must be marked paid before completion.

Do not reject a claim or cancel an order merely because bank notification is delayed. Check the transaction and contact the customer. A late transfer to an expired or cancelled order needs manual resolution; the app does not automatically match or refund it. A payment with an incorrect amount also requires manual resolution.

The payment QR and merchant name are snapshotted at checkout. Updating the current QR does not redirect existing orders to a different payee. Keep access to the original receiving account while outstanding orders are resolved.

## Order and customer data

The receipt URL is a private bearer link: anyone who has it can see that order and act on its permitted customer actions. It is intentionally kept in the URL fragment rather than a query parameter. Customers should not post this link publicly. Customer name, phone and order notes are visible to the business. Payment screenshots are served only to the authenticated owner of that business, not from public image storage.

Food photos and merchant QR images are public assets by design. Do not upload personal payment screenshots as menu images. Payment screenshot uploads belong only in the receipt's payment claim form. Raster PNG, JPEG and WebP uploads are re-encoded; SVG/HTML and oversized images are rejected.

**Receipt and delivery time.** After ordering, the customer sees a short receipt: "Order confirmed! Thank you for ordering" with the delivery or pickup day and time window (set in More > Kitchen & payment settings > Delivery / pickup time; default 11:00 am - 1:00 pm). A DuitNow QR order is not called confirmed until it is paid: it says "Complete your payment below to confirm your order", then "The kitchen is checking your payment" after the customer submits a claim. When you mark an order ready, the heading becomes "Your food is on its way" (delivery) or "Your food is ready for pickup"; completed orders show the feedback form. There is no step-by-step tracker.

**Remember my details.** At checkout, "Remember my details on this phone" is ticked by default. After a successful order, the customer's name, phone number, pickup/delivery choice and delivery address are saved in that phone's browser storage, separately for each kitchen. Next time the checkout is pre-filled with a "Welcome back" note; "Not you?" deletes the saved details from the phone. Unticking the box saves nothing and removes anything saved before. kakiorder's server stores nothing extra for this: it only receives what is submitted with each order, as before. There is deliberately no lookup by phone number, because anyone could then see another person's name and address. On a shared phone, the next person sees the saved details until they tap "Not you?"; mention this in your privacy notice.

Customers must retain the receipt link: there is no customer login, email receipt service or password recovery flow. Customer comments are visible to the owner, not a public review board. Agree a privacy notice, retention policy and contact channel before collecting real customer information. No specific regulatory-compliance certification is claimed.

## Analytics definitions

- **Orders received:** non-cancelled orders for the selected menu date, including unpaid reservations.
- **Portions ordered:** sum of quantities in non-cancelled orders for the selected menu date, including reserved, preparing and completed portions. This is not a count of unique people or paid portions only.
- **Paid order value:** full value of owner-confirmed paid orders for the selected menu date. It is not a bank payout, net profit, gateway settlement report or accounting revenue recognition measure. Payment fees, taxes and refunds are not modeled.
- **Customer love / approval:** likes divided by likes plus dislikes. An absence of votes is not a negative opinion. Each purchased dish can have one current response per completed order; a customer can update that response rather than add duplicate votes.
- **Seven-day charts and preferences:** the selected menu date and the six preceding dates. Dishes are grouped by exact stored name across those dates. Renaming a dish can split its history, and identical names can combine variants. Names should be consistent and distinguish materially different dishes.

Sales popularity and explicit satisfaction are deliberately separate. A highly ordered dish can still have negative feedback; a low-selling dish with no feedback is not labelled disliked. Comments are qualitative context, not automated sentiment classifications.

## Demo data

The sample kitchen, customers, orders, payments and feedback are fictional. The standalone demo seeds its dates relative to the Malaysia date when first opened and then stores changes in that browser. **More > Kitchen & payment settings -> Reset demo data** restores it. Browsers that block local file storage may not persist the demo across sessions.

The server sample workspace is enabled only with `--demo` or `DEMO_MODE=1`; it is shared with anyone who can reach that demo server and must not contain real data. Its sample seed is not a production account. The browser-only demo and server database are separate; changes in one are not synchronized into the other.

## Mobile preparation view

Orders > Prep list totals dish quantities for new/preparing orders that are either
paid or designated pay-at-pickup. Unverified QR orders are excluded. Each dish
shows paid quantities separately from quantities still to be paid at pickup. Ready,
completed and cancelled orders are not included. Kitchen notes remain attached to
their order. These are preparation totals, not reserved pickup slots or forecasts.

## Delivery (optional)

Turn on **Offer delivery** in More > Kitchen & payment settings and write the delivery
details customers should see, for example "Free delivery to selected areas in Teluk Intan".
Customers then choose Pickup or Delivery at checkout. Delivery requires their address; the
server rejects a delivery order without one, and rejects delivery when it is switched off.

The kitchen delivers the food itself. kakiorder does not check whether an address is inside
your area, charge a delivery fee, book a rider or track the trip: agree those with the
customer by phone or WhatsApp. If an address is outside your area, contact the customer
and cancel the order if needed (unpaid orders only, as for pickup).

Order cards show the address under the dishes, and the order details sheet has an Open in
Maps link. "Ready" is shown to the customer as "Out for delivery". Pay at pickup becomes pay
on delivery: record the collection reference in Payments, as for pickup. The CSV export adds
Fulfilment and Delivery address as its last two columns. Customer addresses are personal
data: include them in your privacy notice and retention plan.
