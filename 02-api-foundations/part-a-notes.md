# Lab 2, Part A: API Fundamentals with JSONPlaceholder

## Objective

Learn how to send requests to an API and interpret the responses, using a free practice API (JSONPlaceholder) and the Bruno API client. Every automation tool, from n8n to Power Automate, does these same operations behind a friendly interface, so understanding them first makes the tools easier to use and to debug.

**Tool used:** Bruno (API client)
**API used:** JSONPlaceholder (`https://jsonplaceholder.typicode.com`), a free fake API for testing. Its data is not real, and it does not save changes.
**Screenshots:** in the `screenshots/` folder of this directory.

---

## Results summary

| # | Request | Method | URL | Status | What it demonstrates |
|---|---|---|---|---|---|
| 1 | Get all posts | GET | `/posts` | **200 OK** | Reading a collection (returns an array) |
| 2 | Get one post | GET | `/posts/1` | **200 OK** | Reading one record by ID (returns an object) |
| 3 | Filter posts | GET | `/posts?userId=1` | **200 OK** | Filtering with a query parameter |
| 4 | Create a post | POST | `/posts` | **201 Created** | Creating a new record with a JSON body |
| 5 | Update a post | PATCH | `/posts/1` | **200 OK** | Changing only some fields of a record |
| 6 | Delete a post | DELETE | `/posts/1` | **200 OK** | Removing a record |
| 7 | Request a missing post | GET | `/posts/9999` | **404 Not Found** | How an API reports a record that does not exist |

All seven requests returned the status codes I expected.

---

## Answers to the lab questions

### 1. What status code did each request return?

200, 200, 200, 201, 200, 200 and 404, as shown in the table above. Six requests succeeded, and the seventh was a deliberate error.

### 2. What is the difference between the `/posts` and `/posts/1` responses?

`/posts` returns an **array** (a list written with square brackets `[ ]`) containing many post objects. `/posts/1` returns a single **object** (written with curly brackets `{ }`) representing one post. This matters in automation, because a workflow handling a list has to loop over the items, while one handling a single object reads its fields directly.

### 3. What does `?userId=1` do?

It is a **query parameter**. Everything after the `?` is a filter sent to the server, so the API returns only the posts where `userId` equals 1 instead of all of them. Several filters can be combined with `&`. Filtering on the server is more efficient than downloading everything and filtering afterwards.

### 4. Why did the POST return 201 and not 200?

Status **200** means "OK, the request succeeded." Status **201** means "Created," which is more specific: the request succeeded *and a new resource was created*. Good APIs use 201 for successful creation so that an automation can tell a creation apart from an ordinary read or update.

### 5. Why did `GET /posts/101` fail after the POST succeeded?

JSONPlaceholder is a **fake** API. It accepts a POST and returns what looks like a successful result, including a new `id` of 101, but it does not actually save the data. Looking up post 101 afterwards therefore returns a 404. The lesson is that a success response shows that the server accepted the request, and for important operations an automation should confirm the result, for example by reading the record back. *(Bonus check: I requested post 101 after the POST and confirmed this behaviour.)*

---

## Key concepts I practised

### HTTP methods

| Method | Purpose | Example in the Operations Hub |
|---|---|---|
| GET | Read data | Fetch all overdue service jobs |
| POST | Create a record | Create a new support ticket |
| PUT | Replace a whole record | Replace a customer's full record |
| PATCH | Change some fields | Mark one job as completed |
| DELETE | Remove a record | Delete a draft invoice |

### Status codes seen in this lab

| Code | Meaning | What an automation should do |
|---|---|---|
| 200 | OK | Continue |
| 201 | Created | Continue, and save the new record's ID |
| 404 | Not found | Handle the missing record gracefully instead of crashing |

As a rule of thumb, a **4xx** code means the problem is in my request and I should fix it, while a **5xx** code means the server has a problem and I can retry later.

### Reading JSON

Responses came back as JSON, with named fields (`userId`, `id`, `title`, `body`) and values that can be text, numbers or nested structures. Being able to tell an array from an object, and to find a field inside the response, is the skill that lets me pull the right value into the next step of a workflow.

---

## How this applies to my Operations Hub automations

| Lab skill | Where I will use it |
|---|---|
| GET with a filter | Service reminders: fetch jobs whose status is "scheduled" and whose date is 3 days ahead |
| POST with a JSON body | Support ticket triage: create a ticket from an incoming message (my POST test used an urgent-ticket message shaped like a real one) |
| PATCH | Updating a job's status after a reminder is sent or a customer confirms |
| Handling 404 | Skipping or logging a record that no longer exists instead of stopping the whole workflow |
| Confirming results | Reading a record back after creating it, because a success code alone does not guarantee the data was saved |

---

## What I learned

- Every API call has four parts: a method, a URL, optional headers and parameters, and an optional body. Each response has a status code and usually a body.
- The status code tells me what happened before I even read the data, so a good automation checks it first.
- 201 is not the same as 200, and 404 is not the same as a server crash. Each should be handled differently.
- A fake or test API behaves differently from a real one, so I need to test against real behaviour before trusting a workflow.

## What I would do differently

- Save the requests as a **collection** from the start and name them clearly, so they can be reused and shared (I committed the Bruno collection to this repository).
- Capture the response time alongside the status code, because slow responses matter once automations run on a schedule.
- Practise a request that needs authentication, which comes later in the course.

## Next step

**Part B:** call a real data API (Open-Meteo) for weather in Nairobi, identify the query parameters, and trace values inside nested JSON.