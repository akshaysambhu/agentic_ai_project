import os
import json
import time
import threading
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "dj_ai_employee_main.settings")
django.setup()

from django.test import RequestFactory
from support.views import conversation_stream
from support.event_queue import publish


def test_lesson_100_data_dump():
    print("=" * 60)
    print("RUNNING TEST CASE FOR LESSON 100: DUMPING & LOADING DATA")
    print("=" * 60)
    
    fixture_path = os.path.join("order", "fixtures", "initial_data.json")
    assert os.path.exists(fixture_path), f"Fixture not found at {fixture_path}"
    
    with open(fixture_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    assert isinstance(data, list) and len(data) > 0, "Fixture must be a non-empty list"
    
    models = {item["model"] for item in data}
    print(f" Models present in dump: {models}")
    
    assert "auth.user" in models, "Fixture must contain auth.user records"
    assert "order.product" in models, "Fixture must contain order.product records"
    assert "order.order" in models, "Fixture must contain order.order records"
    
    users = [item for item in data if item["model"] == "auth.user"]
    products = [item for item in data if item["model"] == "order.product"]
    orders = [item for item in data if item["model"] == "order.order"]
    
    print(f" Users in fixture: {len(users)}")
    print(f" Products in fixture: {len(products)}")
    print(f" Orders in fixture: {len(orders)}")
    print(" [PASS] Lesson 100 Fixture Dump is verified and ready for deployment!\n")


def test_lesson_101_sse_connection():
    print("=" * 60)
    print("RUNNING TEST CASE FOR LESSON 101: SSE CONNECTION & STREAMING")
    print("=" * 60)
    
    conv_id = 9999
    factory = RequestFactory()
    request = factory.get(f"/support/dashboard/stream/{conv_id}/")
    
    response = conversation_stream(request, conv_id)
    
    # 1. Verify Status and Content-Type
    assert response.status_code == 200, f"Expected 200, got {response.status_code}"
    assert "text/event-stream" in response["Content-Type"], f"Unexpected Content-Type: {response['Content-Type']}"
    print(f" [PASS] Content-Type: {response['Content-Type']}")
    
    # 2. Verify Anti-buffering & Anti-caching Headers (Lesson 101)
    assert response.get("Cache-Control") == "no-cache", f"Expected Cache-Control: no-cache, got {response.get('Cache-Control')}"
    print(f" [PASS] Cache-Control: {response.get('Cache-Control')}")
    
    assert response.get("X-Accel-Buffering") == "no", f"Expected X-Accel-Buffering: no, got {response.get('X-Accel-Buffering')}"
    print(f" [PASS] X-Accel-Buffering: {response.get('X-Accel-Buffering')} (Reverse-proxy buffering disabled)")
    
    # 3. Verify Live Event Streaming via background publisher
    test_event = {"type": "support", "message": "Live SSE verification message"}
    
    def delayed_publish():
        time.sleep(0.2)
        publish(conv_id, test_event)
        
    t = threading.Thread(target=delayed_publish)
    t.start()
    
    stream_iter = response.streaming_content
    first_chunk = next(stream_iter).decode("utf-8")
    t.join()
    
    print(f" [PASS] Received SSE Chunk: {first_chunk.strip()}")
    
    expected_data = f"data: {json.dumps(test_event)}\n\n"
    assert first_chunk == expected_data, f"Chunk does not match expected SSE format: {first_chunk}"
    
    # 4. Verify Gunicorn thread settings in Procfile & Dockerfile
    with open("Procfile", "r") as f:
        procfile_content = f.read()
    assert "--worker-class gthread" in procfile_content, "Procfile must use gthread"
    assert "--threads" in procfile_content, "Procfile must configure threads"
    assert "--timeout 0" in procfile_content, "Procfile must disable worker timeout for SSE"
    print(" [PASS] Procfile Gunicorn gthread & timeout 0 verified")
    
    with open("Dockerfile", "r") as f:
        dockerfile_content = f.read()
    assert "gthread" in dockerfile_content, "Dockerfile must configure gthread"
    assert "--timeout 0" in dockerfile_content, "Dockerfile must disable timeout for SSE"
    print(" [PASS] Dockerfile Gunicorn gthread & timeout 0 verified")
    
    print("\n [PASS] Lesson 101 SSE Anti-Buffering & Threading verified successfully!\n")


if __name__ == "__main__":
    test_lesson_100_data_dump()
    test_lesson_101_sse_connection()
    print("=" * 60)
    print("ALL TEST CASES PASSED FOR LESSON 100 AND LESSON 101!")
    print("=" * 60)
