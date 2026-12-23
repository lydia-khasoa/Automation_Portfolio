"""
Lab 2, Part D: Calling an API from Python

This script shows how to:
  1. send a GET request with query parameters
  2. set a timeout so a request can never hang forever
  3. check the status code before trusting the response
  4. parse the JSON safely
  5. retry temporary failures with exponential backoff
  6. fail fast on mistakes in the request (4xx), because retrying cannot fix them

Run it from this folder:
    python api_basics.py
"""
import time

import requests

# Status codes that mean "the server had a temporary problem, try again later"
RETRY_STATUS_CODES = {429, 500, 502, 503, 504}


class ClientRequestError(Exception):
    """The request itself is wrong (a 4xx status). Retrying will not help."""


class ServiceUnavailableError(Exception):
    """The service still failed after all retries (5xx, 429, timeout or no connection)."""


class InvalidResponseError(Exception):
    """The server answered successfully, but the body was not valid JSON."""


def get_json(url, params=None, retries=3, timeout=10, backoff=1.0):
    """
    GET a URL and return the parsed JSON.

    - Temporary problems (timeouts, no connection, 429 and 5xx) are retried,
      waiting 1s, 2s, 4s... between attempts (exponential backoff).
    - A 4xx error raises ClientRequestError straight away, with no retry.
    """
    last_problem = "unknown problem"

    for attempt in range(1, retries + 1):
        try:
            response = requests.get(url, params=params, timeout=timeout)
        except (requests.Timeout, requests.ConnectionError) as error:
            last_problem = f"network problem ({type(error).__name__})"
        else:
            if response.ok:  # any 2xx status
                try:
                    return response.json()
                except ValueError:
                    raise InvalidResponseError(f"Response from {url} was not valid JSON") from None
            if response.status_code in RETRY_STATUS_CODES:
                last_problem = f"server returned {response.status_code}"
            else:
                # 4xx: the request is wrong. Report it clearly and stop.
                raise ClientRequestError(
                    f"{response.status_code} for {response.url} -> {response.text[:200]}"
                )

        if attempt < retries:
            wait = backoff * 2 ** (attempt - 1)
            print(f"  Attempt {attempt} of {retries} failed ({last_problem}). Retrying in {wait:g}s...")
            time.sleep(wait)

    raise ServiceUnavailableError(f"Gave up after {retries} attempts: {last_problem}")


# ---------------------------------------------------------------- demos
def show_post():
    post = get_json("https://jsonplaceholder.typicode.com/posts/1")
    print("Post title:", post["title"])


def show_user_posts():
    posts = get_json("https://jsonplaceholder.typicode.com/posts", params={"userId": 1})
    print(f"User 1 has {len(posts)} posts")


def show_nairobi_weather():
    data = get_json(
        "https://api.open-meteo.com/v1/forecast",
        params={
            "latitude": -1.2864,
            "longitude": 36.8172,
            "timeout": 0.001,
            "current": "temperature_2m,relative_humidity_2m,wind_speed_10m",
            "timezone": "Africa/Nairobi",
        },

   )
    temperature = data["current"]["temperature_2m"]
    unit = data["current_units"]["temperature_2m"]
    print(f"Nairobi right now: {temperature} {unit}")


def demo_client_errors():
    """Two requests that are wrong on purpose. They fail fast, with no retries."""
    try:
        get_json("https://jsonplaceholder.typicode.com/posts/9999")
    except ClientRequestError as error:
        print("Handled a missing record:", error)

    try:
        get_json("https://api.open-meteo.com/v1/forecast", params={"latitude": 999, "longitude": 36.8})
    except ClientRequestError as error:
        print("Handled a bad parameter:", error)


if __name__ == "__main__":
    try:
        print("--- 1. One post")
        show_post()
        print("--- 2. Filtered list")
        show_user_posts()
        print("--- 3. Real data, nested JSON")
        show_nairobi_weather()
        print("--- 4. Errors handled on purpose")
        demo_client_errors()
    except ServiceUnavailableError as error:
        print("The service is unavailable:", error)
    except InvalidResponseError as error:
        print("Unexpected response:", error)