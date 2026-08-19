import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests

URL = "http://127.0.0.1:8000/api/v1/screener"

TOTAL_REQUESTS = 10


def call_api(call_number):
    start = time.perf_counter()

    try:
        response = requests.get(URL, timeout=30)

        elapsed = time.perf_counter() - start

        return {
            "call": call_number,
            "status_code": response.status_code,
            "time": elapsed,
            "success": response.ok,
        }

    except (OSError, RuntimeError, ValueError) as exc:
        elapsed = time.perf_counter() - start

        return {
            "call": call_number,
            "status_code": None,
            "time": elapsed,
            "success": False,
            "error": str(exc),
        }


print()
print("==============================================")
print("Screener API Concurrent Load Test")
print("==============================================")
print(f"URL: {URL}")
print(f"Concurrent requests: {TOTAL_REQUESTS}")
print("Requirement: all 10 complete within 10 seconds")
print()


overall_start = time.perf_counter()

results = []

with ThreadPoolExecutor(max_workers=TOTAL_REQUESTS) as executor:
    futures = [executor.submit(call_api, i) for i in range(1, TOTAL_REQUESTS + 1)]

    for future in as_completed(futures):
        result = future.result()

        results.append(result)

        if result["success"]:
            print(
                f"Call {result['call']:02d}: "
                f"{result['time']:.3f} sec | "
                f"HTTP {result['status_code']} | PASS"
            )

        else:
            print(
                f"Call {result['call']:02d}: "
                f"{result['time']:.3f} sec | "
                f"FAIL | "
                f"{result.get('error', '')}"
            )


total_time = time.perf_counter() - overall_start

successful = [r for r in results if r["success"]]

failed = [r for r in results if not r["success"]]


print()
print("==============================================")
print("Final Results")
print("==============================================")

print(f"Total elapsed time : {total_time:.3f} sec")

print(f"Successful calls   : {len(successful)}/{TOTAL_REQUESTS}")

print(f"Failed calls       : {len(failed)}/{TOTAL_REQUESTS}")

if successful:
    max_time = max(r["time"] for r in successful)

    avg_time = sum(r["time"] for r in successful) / len(successful)

    print(f"Average request   : {avg_time:.3f} sec")

    print(f"Slowest request   : {max_time:.3f} sec")


print()

if len(successful) == TOTAL_REQUESTS and total_time < 10:
    print("RESULT: PASS - All 10 concurrent requests completed within 10 seconds.")

else:
    print("RESULT: FAIL - Load-test requirement was not satisfied.")

print("==============================================")
print()
