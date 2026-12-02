# -*- coding: utf-8 -*-
"""
Notify Worker Bot - Send notifications to workers
"""
from app.bots.base_bot import BaseBot, _now
from typing import Dict, Any
from datetime import datetime

class NotifyWorkerBot(BaseBot):
    """Send notifications to workers via SMS, email, or Telegram."""
    
    BOT_NAME = "NotifyWorker"
    BOT_DESCRIPTION = "Send notifications to workers (SMS/email/Telegram)"
    BOT_VERSION = "1.0"
    SCHEDULE_TYPE = None
    SCHEDULE_PATTERN = None
    
    NOTIFICATION_TYPES = {
        "shift_reminder": {"description": "Remind workers about upcoming shift"},
        "urgent": {"description": "Urgent message (high priority)"},
        "task_assignment": {"description": "Assign new task to worker"},
        "weather_alert": {"description": "Alert about weather conditions"},
    }
    
    CHANNELS = ["sms", "email", "telegram"]
    
    def validate_params(self) -> bool:
        required = ["notification_type", "recipient_id", "channels"]
        for key in required:
            if key not in self.params:
                raise ValueError(f"Missing required parameter: {key}")
        
        notif_type = self.params["notification_type"]
        if notif_type not in self.NOTIFICATION_TYPES:
            raise ValueError(f"Invalid notification_type: {notif_type}")
        
        channels = self.params["channels"]
        if not isinstance(channels, list):
            raise ValueError("channels must be a list")
        for ch in channels:
            if ch not in self.CHANNELS:
                raise ValueError(f"Invalid channel: {ch}")
        
        return True
    
    def execute(self) -> Dict[str, Any]:
        notif_type = self.params["notification_type"]
        recipient_id = self.params["recipient_id"]
        channels = self.params["channels"]
        
        self.log(f"Sending {notif_type} notification to {recipient_id}")
        self.set_progress(0.1)
        
        contact_info = self._get_contact_info(recipient_id)
        self.set_progress(0.2)
        
        message = self._compose_message(notif_type)
        self.set_progress(0.4)
        
        results = {}
        for i, channel in enumerate(channels):
            self.log(f"Sending via {channel.upper()}...")
            success = self._send_via_channel(channel, contact_info, message)
            results[channel] = success
            self.set_progress(0.4 + (0.5 / len(channels)) * (i + 1))
        
        self.set_progress(1.0)
        
        return {
            "notification_type": notif_type,
            "recipient_id": recipient_id,
            "message": message,
            "channels_used": channels,
            "results": results,
            "all_succeeded": all(results.values()),
            "sent_at": _now().isoformat(),
        }
    
    def _get_contact_info(self, recipient_id: str) -> Dict[str, str]:
        self.log(f"  Looking up contact info for {recipient_id}")
        contacts = {
            "worker_123": {"name": "Ivan", "phone": "+375291234567", "email": "ivan@lesovod.ru"},
            "worker_456": {"name": "Maria", "phone": "+375299876543", "email": "maria@lesovod.ru"},
        }
        if recipient_id not in contacts:
            raise ValueError(f"Recipient not found: {recipient_id}")
        info = contacts[recipient_id]
        self.log(f"  Found contact: {info.get('name', recipient_id)}")
        return info
    
    def _compose_message(self, notif_type: str) -> str:
        messages = {
            "shift_reminder": "Reminder: shift starts tomorrow at 7:00.",
            "urgent": self.params.get("message", "Important message"),
            "task_assignment": "New task assigned to you. Check the app.",
            "weather_alert": "Alert: thunderstorm warning. Stay safe.",
        }
        message = messages.get(notif_type, "New notification")
        self.log(f"  Composed message: {message[:50]}...")
        return message
    
    def _send_via_channel(self, channel: str, contact_info: Dict[str, str], message: str) -> bool:
        try:
            if channel == "sms":
                phone = contact_info.get("phone")
                if not phone:
                    self.log(f"  No phone number for SMS", level="warn")
                    return False
                self.log(f"  SMS sent to {phone}")
            elif channel == "email":
                email = contact_info.get("email")
                if not email:
                    self.log(f"  No email address", level="warn")
                    return False
                self.log(f"  Email sent to {email}")
            elif channel == "telegram":
                self.log(f"  Telegram message sent")
            return True
        except Exception as e:
            self.log(f"  Failed to send via {channel}: {str(e)}", level="error")
            return False
