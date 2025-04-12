from seleniumbase import BaseCase
import time

class ChatGPTMonitor(BaseCase):
    def login_to_chatgpt(self):
        """Log in to ChatGPT account."""

        # self.driver_options.add_argument("--disable-blink-features=AutomationControlled")
        # # You can also set your own user agent, e.g.:
        # self.driver_options.add_argument(
        #     "--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
        # )

        # Open ChatGPT login page
        self.open("https://chatgpt.com/")
        # self.load_cookies("cookies")
        
        # Login flow - replace with actual steps for your login process
        self.click("button[data-testid='login-button']")
        self.sleep(300) 
        self.type("input[name='email']", "johnson.eric321@gmail.com")  # Replace with your email
        self.click("button:contains('Continue')")
        self.type("input[name='password']", "your_password")  # Replace with your password
        self.click("button:contains('Continue')")
        
        # Wait for the login process to complete
        self.wait_for_element_visible("#chat-container")

    def open_chat(self, chat_name):
        """Open a specific chat by its name."""
        self.type("input[placeholder='Search chats']", chat_name)
        self.click(f"div:contains('{chat_name}')")
        self.wait_for_element_visible(".chat-message")

    def monitor_chat_for_messages(self, phrase, interval=5):
        """Monitor a chat for messages containing a specific phrase."""
        start_time = time.time()

        while True:
            self.refresh()
            self.wait_for_element_visible(".chat-message")

            # Get all messages from the chat
            messages = self.find_elements(".chat-message")

            # Look for new messages from ChatGPT containing the target phrase
            for message in messages:
                timestamp = message.get_attribute("data-timestamp")  # Adjust based on the site structure
                content = message.text
                
                if "ChatGPT" in message.get_attribute("class") and phrase in content:
                    # Convert timestamp and check if it is more recent than start_time
                    message_time = float(timestamp)  # Adjust parsing as needed
                    if message_time > start_time:
                        print(f"New message: {content}")

            time.sleep(interval)

    def test_monitor_chatgpt(self):
        self.login_to_chatgpt()
        self.open_chat("Drink Maker Chan")
        self.monitor_chat_for_messages("coming right up")

# Note: Replace "your_email@example.com" and "your_password" with actual credentials.
# To execute the test, run `pytest` or `nosetests` with SeleniumBase environment properly configured.
