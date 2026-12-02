
from services.ntfy_notification_service import send_ntfy_notification

result = send_ntfy_notification(
    title="AI-RCA Test Alert",
    message="Success! Your AI-RCA backend is connected to ntfy.",
    priority="high"
)

if result:
    print("Notification sent successfully!")
else:
    print("Notification sending failed. Check backend logs.")
