# Lab 2, Part C: Catching a Webhook

## Objective

See exactly what a receiving system gets when another system sends it a message. I used **webhook.site** as a stand-in receiver and sent it a POST request shaped like a support ticket from the Operations Hub. This is the receiving end of what Part A and Part B showed from the sending end, and it is how automations like the support ticket triage process are triggered.

**Tools used:** Bruno (sender) and webhook.site (receiver)
**Data used:** a synthetic ticket matching the columns of the Operations Hub `support_tickets` table. No real customer data was sent.
**Screenshots:** in the `screenshots/` folder of this directory (files 13 to 16).

---

## What a webhook is

A webhook is a message that one system sends to a web address belonging to another system **the moment something happens**. The receiver does not have to keep asking. In my lab the "event" was a new support ticket, and the receiver was a temporary URL that simply recorded whatever arrived.

| | Polling | Webhook |
|---|---|---|
| Who starts it | The receiver asks "anything new?" on a timer | The sender pushes the message when the event happens |
| Delay | Up to the length of the polling interval | Near real time |
| Efficiency | Wasteful, because most checks find nothing | Efficient, because messages are sent only when needed |
| Needs | Nothing special from the sender | The receiver must expose a URL, and should verify who is calling |

---

## What I did

| # | Request | Method | What I sent | Result |
|---|---|---|---|---|
| 13 | Send a ticket | POST | JSON body with `ticket_id` 9001, an urgent brakes message and `status: open` | Bruno showed **200 OK**; webhook.site recorded the request |
| 14 | Query-string test | GET | `?ticket_id=9001&status=open` and no body | Recorded as a GET, with the values listed under query strings |
| A | Custom header | POST | Added `X-Source: bruno-lab` | The header appeared among the received headers |
| B | Duplicate send | POST | The identical ticket, sent twice | Two separate entries with the same `ticket_id` |
| D | Wrong Content-Type (optional) | POST | `Content-Type` changed to `text/plain` | The request still arrived, but the request content area in webhook.site was **empty**, so the body was not shown as it was with `application/json` |

---

## What the receiver saw

Clicking a request in webhook.site showed it broken into parts:

| Part | What I saw | Who put it there |
|---|---|---|
| **Method** | `POST` | I chose it in Bruno |
| **URL** | My unique webhook.site address | I pasted it into Bruno |
| **`content-type` header** | `application/json` | Set by Bruno when I chose the JSON body type |
| **`content-length` header** | The size of the body in bytes | Added automatically by Bruno |
| **`host` header** | `webhook.site` | Added automatically by Bruno |
| **`user-agent` header** | `bruno-runtime/4.4.0` (names the tool and version that sent the request) | Added automatically by Bruno |
| **Body (raw content)** | My ticket JSON, exactly as written | I wrote it |
| **Time and size** | When it arrived and how large it was | Recorded by the receiver |

The most important observation is that **a request carries more information than the data I typed.** The headers describe the message and identify its sender. A real receiving system can read both, and it can use headers to decide how to handle the body.

---

## Answers to the lab questions

### 1. Which method, `content-type` header and body did webhook.site show?

The method was **POST**. The `content-type` header was **`application/json`**. The body was the ticket JSON (`ticket_id`, `customer_id`, `channel`, `subject`, `message`, `created_at`, `status`), unchanged from what I wrote in Bruno.

### 2. Name three headers you did not set yourself. Who added them?

`content-length`, `host` and `user-agent`. Bruno added them automatically when it built the request. A receiver sees them as part of every request, and `user-agent` in particular tells the receiver which software sent it.

### 3. What happened when you sent the same ticket twice, and how could a receiver tell it was a duplicate?

webhook.site recorded **two separate entries**. It stores whatever arrives and does not judge whether a message is new. A real receiver would use the **`ticket_id`** to recognise the repeat: before creating a ticket, it checks whether ticket 9001 already exists, and if so it ignores the second message. Duplicates are normal in practice. Senders often resend a webhook when they do not receive a quick success reply, so the receiver has to be safe to run twice with the same message. This property is called **idempotency**.

### 4. Why is a webhook better than polling for catching an urgent ticket? When would polling still be necessary?

A webhook delivers the ticket in seconds, which matters when the message says brakes are failing. Polling every 10 minutes could delay that response by up to 10 minutes and waste effort checking an empty inbox the rest of the time. Polling is still necessary when the other system **does not offer webhooks**, such as some older systems and many email inboxes, or when a firewall prevents the sender from reaching my URL.

### 5. How can a receiver tell that a request is genuine?

Anyone who learns the URL could send fake requests to it, so the receiver needs a way to check. Common options are:

- **A shared secret in a header:** the sender includes a secret token that only it and the receiver know, and the receiver rejects requests without the right one.
- **A signature:** the sender computes a signed code from the body using a shared secret, and the receiver recomputes it to confirm the body was not altered.
- **HTTPS only,** so the data and token cannot be read in transit.
- **Rejecting unknown senders,** for example by checking an allowed list where that is practical.

This connects to the authentication methods from Module 2, where the principle was to treat a secret like a password and never expose it publicly.

### 6. Why shouldn't you send real customer data to a free webhook.site URL?

On the free version, **anyone who has the URL can view the requests sent to it**, so sending real names, phone numbers or messages would expose them. The free URLs also expire after a short time and accept only a limited number of requests, so they are for testing, not for a working system. In this lab I used only a synthetic ticket for that reason.

---

## What a safe receiving workflow looks like

Putting the lessons together, the receiving side of a ticket webhook should do this in order:

1. **Check the secret or signature.** Reject the request if it fails.
2. **Check the content type and required fields.** Return a 4xx error for malformed data.
3. **Check for a duplicate** using `ticket_id`.
4. **Save the ticket** and write a log entry.
5. **Reply quickly with a 2xx status** so the sender knows it arrived and does not resend.
6. **Do the slower work afterwards,** such as AI classification and notifications.

Replying fast and processing afterwards matters because senders often treat a slow or failed reply as a delivery failure and send the message again, which creates the duplicates described above.

---

## How this applies to my projects

### Support ticket triage (Process 3)

The first step of my target process is "capture and normalise the ticket." A webhook from the web form or email tool would start the whole workflow. The tests in this lab map onto the design:

| Lab finding | Design decision |
|---|---|
| Receivers see headers as well as the body | Validate `content-type` and a secret header before trusting the data |
| Duplicates arrive as separate entries | Check `ticket_id` before creating a ticket (idempotency) |
| The request carries a timestamp and size | Store the receipt time, and standardise ticket times to UTC |
| Free test receivers are public | Use only synthetic data while developing, and a private, authenticated endpoint in production |

### Other processes

Service reminders and low-stock alerts are triggered by a **schedule** rather than a webhook, but the same ideas apply. Any step that calls another system's API should send the right headers and handle duplicate runs safely.

---

## Key takeaways

- A webhook **pushes** a message the moment an event happens, while polling asks repeatedly on a timer.
- A request is **more than its body**: the method, URL, headers and timing all reach the receiver.
- Some headers are added automatically by the tool that sends the request.
- **Duplicates happen.** Design the receiver so that processing the same message twice has the same result as processing it once.
- **Verify who is calling.** An open URL will accept messages from anyone, so use a secret or signature.
- **Reply fast, process later,** to avoid timeouts and resends.
- Never send real personal data to a public test endpoint.

## What I would do differently

- Crop or blur the unique webhook URL in screenshots before committing them to a public repository.
- Test a failure case too, for example by making the receiver return an error, to see how the sender should react.
- Save the webhook request in the Bruno collection with a clear name so it can be reused in later phases.

## Next step

**Part D:** call an API from Python using the `requests` library, check the status code, parse the JSON, and add a timeout and retry with backoff for temporary failures.