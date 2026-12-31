type InfoPage = { title: string; draft?: boolean; sections: [string, string[]][] };

export const pages: Record<string, InfoPage> = {
  about: { title: "About us", draft: true, sections: [
    ["Who we are", ["{name} is a house for stoles, shawls and ghutras. We choose pieces for the quality of their fibre, the care of their weave and the way they wear over years."]],
    ["What we promise", ["Clear fabric and size information, honest photographs, prices with GST included, and help from a person when you need it."]],
  ] },
  craftsmanship: { title: "Our craftsmanship and heritage", draft: true, sections: [
    ["The shawl", ["Shawl making in Kashmir and the hill states is centuries old. Sozni needlework builds a pattern stitch by stitch, while Jamawar designs carry dense paisley across the cloth."]],
    ["The stole", ["Banaras is known for silk and zari brocade, and Bhagalpur for its tussar and cotton weaves."]],
    ["The ghutra", ["Worn across the Arabian Peninsula, the ghutra is a square of fine cloth, plain white or woven in a check, folded and held with an agal."]],
    ["How we choose", ["Each product page states the material and origin we have been given for that piece."]],
  ] },
  faq: { title: "Frequently asked questions", draft: true, sections: [
    ["Do I need an account to order?", ["No. You can check out as a guest and track the order with its number and your email or mobile."]],
    ["How can I pay?", ["UPI, cards, net banking and wallets through Razorpay. Cash on Delivery is offered on eligible PIN codes with a fee of {codfee}."]],
    ["When is delivery free?", ["On eligible addresses when your order is {free} or more after discounts."]],
    ["Can I return a piece?", ["Yes, within {days} days of delivery, unused and with tags."]],
    ["Money left my account but the order says pending.", ["Do not pay again. The order updates once the bank confirms. If it has lapsed by then, the money is refunded."]],
  ] },
  "shipping-policy": { title: "Shipping policy", draft: true, sections: [
    ["Delivery areas", ["Enter your PIN code on any product page to see availability and estimated dates."]],
    ["Charges", ["Charges depend on destination and weight. Delivery is free on eligible addresses for orders of {free} or more."]],
    ["Tracking", ["When your parcel ships we send the carrier and tracking number, also shown on your order page."]],
  ] },
  "returns-policy": { title: "Return and refund policy", draft: true, sections: [
    ["Cancellations", ["You can cancel from your order page until the parcel is packed. Prepaid amounts are refunded in full."]],
    ["Returns", ["Request a return from your order page within {days} days of delivery. Pieces must be unused, unwashed and tagged. Delivery and Cash on Delivery fees are not refunded."]],
    ["Refunds", ["Refunds for online payments go back to the original method after we receive the item; banks typically take several working days. For Cash on Delivery orders we will ask for bank or UPI details."]],
  ] },
  privacy: { title: "Privacy policy", draft: true, sections: [
    ["What we collect", ["Your name, contact details, delivery addresses, order history and messages you send us. Card details are entered with the payment provider and never reach our servers."]],
    ["How we use it", ["To fulfil orders, send order updates, give support and, only with your consent, send offers and bag reminders."]],
    ["Who we share it with", ["Payment, delivery, email and SMS providers, only as needed to serve your order."]],
    ["Your choices", ["Unsubscribe at any time. To see, correct or delete your data, write to {email}."]],
  ] },
  terms: { title: "Terms and conditions", draft: true, sections: [
    ["The seller", ["{name}, {address}. Contact: {email}, {phone}."]],
    ["Orders and prices", ["Prices are in Indian rupees and include GST. An order is accepted once it is confirmed. If we cannot fulfil it we refund any payment."]],
    ["Products", ["Colours can differ slightly between screens and cloth. Handwork has small variations."]],
    ["Law", ["These terms are governed by the laws of India."]],
  ] },
  care: { title: "Product care guide", sections: [
    ["Wool and pashmina", ["Dry clean. Air after wearing, fold rather than hang, and store in a cotton bag with cedar."]],
    ["Silk", ["Dry clean. Keep away from perfume and direct sun. Iron on low heat on the reverse."]],
    ["Cotton ghutras", ["Hand wash in cold water with mild soap, dry in shade and iron while slightly damp for a crisp fold."]],
    ["Modal and viscose", ["Hand wash cold, do not wring, dry flat."]],
  ] },
};
