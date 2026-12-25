# Lab 2, Part D: Calling an API from Python

## Objective

Write my first piece of automation code: a Python script that calls an API safely. In Parts A to C I sent requests by hand with Bruno. Here I turned the same ideas into code that can run unattended, which means it must never hang, must check what comes back, must retry temporary problems, and must stop clearly when the request itself is wrong.

**Language and library:** Python 3.13 and the `requests` library, run in PyCharm on Windows
**Files:** `api_basics.py` (the script) and `test_api_basics.py` (offline tests)
**APIs used:** JSONPlaceholder and Open-Meteo, as in Parts A and B

---

## What the script does

The main function is `get_json(url, params, retries, timeout, backoff)`. It sends a GET request and returns the parsed JSON. The design decisions are the important part:

| Design decision | How it appears in the code | Why |
|---|---|---|
| **Timeout** on every request | `timeout=10` by default | A stalled server must never freeze a workflow forever. The `requests` library has no timeout unless I set one |
| **Check the status** before using the data | `response.ok` (true for any 2xx) | A failed response may contain no usable data |
| **Parse JSON safely** | `response.json()` inside a try block | A server can answer 200 with a body that is not JSON |
| **Retry temporary problems** | Status codes 429, 500, 502, 503 and 504, timeouts and connection failures | These usually clear up by themselves |
| **Exponential backoff** | Wait `backoff × 2^(attempt − 1)`: 1s, 2s, 4s, and so on | Gives a struggling server time to recover and avoids hammering it |
| **Fail fast on 4xx** | Raises `ClientRequestError` immediately | A wrong request fails again every time, so retrying only wastes time |
| **Give up after a limit** | Raises `ServiceUnavailableError` after the allowed attempts | An automation must not retry forever |

### Three custom errors

| Error | Meaning | What an automation should do |
|---|---|---|
| `ClientRequestError` | The request is wrong (a 4xx status) | Log the full message, alert the owner, **do not retry** |
| `ServiceUnavailableError` | Still failing after all retries (5xx, 429, timeout or no connection) | Alert the owner, and try again at the next scheduled run or from a queue |
| `InvalidResponseError` | The server said success but the body was not valid JSON | Log the raw response and investigate, because the API may have changed |

Separating the errors matters because each one needs a different response. A single generic "something failed" error would hide that.

---

## Results of my runs

### Normal behaviour

In every run, sections 1 and 2 worked against JSONPlaceholder:

- **Section 1** printed the title of post 1: `sunt aut facere repellat provident occaecati excepturi optio reprehenderit`
- **Section 2** printed `User 1 has 10 posts`, using the query parameter `userId=1` from Part A, now passed as `params={"userId": 1}` in code

### Experiments on the failure handling

For each experiment I changed one thing in the Nairobi weather call (section 3) and ran the script.

| # | What I changed | What happened | Exception type |
|---|---|---|---|
| 1 | Added `timeout=0.001` to `get_json(...)` | Failed on every attempt. Waits of **1s, then 2s**, then gave up after 3 attempts | `ConnectTimeout` |
| 2 | Changed the host to the unreachable `api.open-meteo.invalid` | Failed on every attempt. Waits of **1s, then 2s**, then gave up after 3 attempts | `ConnectionError` |
| 3 | Used `retries=5, backoff=0.5` | Waits of **0.5s, 1s, 2s, then 4s**, then gave up after 5 attempts | `ConnectionError` |

Experiment 3 was still failing with a `ConnectionError`, which suggests it ran against the unreachable address from experiment 2, so the retry pattern is what I was testing.

**What I observed:**

- **The waits double each time** (1, 2, 4 in the defaults; 0.5, 1, 2, 4 when I changed the starting value). That is exponential backoff in action.
- **There is one fewer wait than attempts**, because the script does not wait after the last attempt. Three attempts gave two waits, and five attempts gave four.
- **The waits add up.** In experiment 3 the script waited 0.5 + 1 + 2 + 4 = **7.5 seconds** before giving up, even though every request failed instantly. This is why retries and backoff must always have limits. Unlimited retrying could keep a workflow busy for a very long time.
- **Different failures produce different exception names.** A tiny timeout gave `ConnectTimeout` (the connection could not be made in time), while an address that does not exist gave `ConnectionError`. The script handled both the same way, as a temporary network problem.
- **When the failure happened in section 3, the script stopped there.** Section 4 (the deliberate error demos) never ran in those experiments, because the `ServiceUnavailableError` ended the program. That is the intended behaviour: an unrecoverable failure should stop the workflow.
- **The final message was readable.** "Gave up after 3 attempts: network problem (ConnectTimeout)" says what happened and how hard it tried, which is what someone reading a log needs.

---

## Offline tests

The extra file `test_api_basics.py` starts a small fake server on my own computer that behaves badly on purpose, so the retry logic can be proven without depending on the internet. I ran it in PyCharm:

**Result: 7 tests ran in 5.8 seconds, and all passed (OK).**

| Test | What it proves |
|---|---|
| Success returns parsed JSON | The normal path works |
| Temporary failure is retried until it works | A server that fails twice with 503 and then succeeds is handled: 3 calls in total |
| Gives up after the allowed retries | A server that always fails stops after exactly 3 attempts |
| Client error is not retried | A 404 raises `ClientRequestError` immediately |
| Invalid JSON is reported | A 200 with a non-JSON body raises `InvalidResponseError` |
| Timeout is retried then reported | A slow server leads to retries, then `ServiceUnavailableError` |
| Unreachable server is reported | Connection failures are retried, then reported |

The retry messages in the output (for example "Attempt 1 of 3 failed (server returned 503). Retrying in 0.05s...") confirm the backoff doubling in the tests as well. The tests use tiny waits so they finish quickly.

**About the long error traces in my test output:** the run printed some `ConnectionAbortedError [WinError 10053]` tracebacks even though every test passed. They came from the *fake server*, not from my script. When a timeout test makes my script hang up on the slow server, the server then tries to reply to a connection that is already closed, and Windows reports that as an error. It is harmless noise. I fixed the test file so the fake server ignores that error (`except ConnectionError`), which also covers the Windows version of it.

---

## Answers to the lab questions

### 1. What does the script do when it gets a 404, and why does it not retry?

It raises `ClientRequestError` straight away, with the status, the full URL and the start of the response body. It does not retry because a 404 means the record does not exist, and asking again will not create it. Retrying a 4xx would only waste time and, with many items, could trigger rate limits. My test suite confirmed this: the "client error is not retried" test passed.

### 2. What does it do on a 503, and how long does it wait between attempts?

A 503 means the server has a temporary problem, so the script retries. With the defaults it makes up to 3 attempts and waits 1 second after the first failure and 2 seconds after the second, then raises `ServiceUnavailableError`. The wait is `backoff × 2^(attempt − 1)`, so the starting `backoff` value controls the whole pattern, as my 0.5-second experiment showed.

### 3. Why is a timeout necessary?

Without one, a request to a server that has stalled can wait indefinitely, and an automation waiting on it would silently freeze, which is worse than failing loudly. My first experiment showed the mechanism working: with a timeout of 0.001 seconds the call gave up immediately, was retried, and ended with a clear error message. The `requests` library has no default timeout, so I must always set one.

### 4. What are the three custom errors for, and how would an automation react differently to each?

They separate "my request is wrong" (`ClientRequestError`: log and alert, never retry), "the service is down or unreachable" (`ServiceUnavailableError`: alert, and try again at the next scheduled run or from a queue) and "the answer is unusable" (`InvalidResponseError`: save the raw response and investigate, because the API may have changed). Naming them separately lets the calling code use a different `except` block for each, instead of treating every failure the same.

### 5. What happened in my three experiments?

See the experiments table above. In short: a tiny timeout and an unreachable address both led to retries with doubling waits and then a clear "gave up" message, and a larger retry count with a smaller starting wait gave 4 waits adding up to 7.5 seconds.

### 6. Why can retrying cause trouble if the request creates something, such as a POST that makes a ticket?

If a POST times out, I do not know whether the server received it. The server may have created the ticket and only the *reply* got lost. Retrying then creates a **second ticket**. This is the duplicate problem from Part C. GET requests are safe to retry because they only read. For POST requests I would need protection such as:

- checking whether a record with the same `ticket_id` already exists before creating it,
- sending an **idempotency key**, a unique ID the server uses to recognise a repeat, where the API supports it, or
- retrying only when I am sure the request did not go through.

This is why `get_json` handles only GET requests. Adding POST support would need one of these safeguards.

---

## Improvement I spotted from my own output

Each failed run ended with **"Process finished with exit code 0"**, even though the script printed "The service is unavailable". Exit code 0 means "success" to the operating system. A scheduler, a GitHub Actions job or a workflow tool would therefore think the run succeeded and would not raise an alert.

**Fix to apply later:** in the `except` blocks at the bottom of the script, exit with a non-zero code, for example `sys.exit(1)`, so that automated runners can detect the failure. This matters more as soon as the script runs without me watching it.

---

## How this applies to my projects

| Skill from this lab | Where I will use it |
|---|---|
| Timeout on every call | Every scheduled automation, so one slow service cannot block the whole run |
| Retry with backoff on 429 and 5xx | Fetching jobs, stock levels or ticket data from the Operations Hub systems |
| Fail fast on 4xx | Logging a bad query and alerting me, instead of retrying forever |
| Separate error types | Deciding whether to alert, retry later, or investigate |
| Reading nested JSON in code | `data["current"]["temperature_2m"]` is the same path I found by hand in Part B, and the same idea will pull values out of ticket and job records |
| Offline tests with a fake server | A repeatable way to prove error handling works before relying on it |
| Exit codes | Making scheduled runs report failure correctly |

For **TerraPulse**, the weather function in this script is a working first piece of a "run or no-run" message: it already fetches and reads the live forecast data and handles a failing weather service.

---

## Key takeaways

- Code that calls an API must always set a **timeout**, check the **status**,