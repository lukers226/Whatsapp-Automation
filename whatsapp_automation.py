from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.common.exceptions import TimeoutException, NoSuchElementException, WebDriverException
from webdriver_manager.chrome import ChromeDriverManager
import time
import os
import logging
from datetime import datetime
import threading
import uuid
import psutil
import shutil
import tempfile


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class WhatsAppAutomation:
    _instance = None
    _lock = threading.Lock()
    _initialization_lock = threading.Lock()
    _operation_lock = threading.Lock()
    
    def __new__(cls, chrome_profile_path=None):
        """Singleton pattern to ensure only one instance"""
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super(WhatsAppAutomation, cls).__new__(cls)
        return cls._instance
    
    def __init__(self, chrome_profile_path=None):
        # Only initialize once
        if hasattr(self, '_initialized'):
            return
        
        self.driver = None
        self.chrome_profile_path = None
        self.is_logged_in = False
        self.is_initializing = False
        self.last_status_check = 0
        self.cached_status = {"status": "disconnected", "message": "Driver not initialized"}
        self._initialized = True
        
    def _kill_existing_chrome_processes(self):
        """Kill any existing Chrome processes that might be using profiles"""
        try:
            for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
                if proc.info['name'] and 'chrome' in proc.info['name'].lower():
                    cmdline = proc.info['cmdline']
                    if cmdline and any('--user-data-dir' in arg for arg in cmdline):
                        try:
                            proc.kill()
                            proc.wait(timeout=3)
                            logger.info(f"Killed Chrome process: {proc.info['pid']}")
                        except:
                            pass
        except Exception as e:
            logger.warning(f"Error killing Chrome processes: {str(e)}")
    
    def _cleanup_profile_directories(self):
        """Clean up old profile directories"""
        try:
            temp_dir = tempfile.gettempdir()
            for item in os.listdir(temp_dir):
                if item.startswith('whatsapp_chrome_profile_') and os.path.isdir(os.path.join(temp_dir, item)):
                    try:
                        shutil.rmtree(os.path.join(temp_dir, item))
                        logger.info(f"Cleaned up profile directory: {item}")
                    except:
                        pass
        except Exception as e:
            logger.warning(f"Error cleaning up profiles: {str(e)}")
    
    def _create_unique_profile_path(self):
        """Create a unique profile path using temporary directory"""
        temp_dir = tempfile.gettempdir()
        unique_id = uuid.uuid4().hex[:8]
        profile_path = os.path.join(temp_dir, f"whatsapp_chrome_profile_{unique_id}")
        return profile_path
        
    def initialize_driver(self):
        """Initialize Chrome driver with WhatsApp Web session - Thread safe"""
        with self._initialization_lock:
            # Check if already initialized or initializing
            if self.is_initializing:
                logger.info("Driver initialization already in progress, waiting...")
                # Wait for other initialization to complete
                for _ in range(30):  # Wait up to 30 seconds
                    time.sleep(1)
                    if not self.is_initializing:
                        break
                return self.driver is not None
            
            if self.driver:
                logger.info("Driver already initialized")
                return True
                
            self.is_initializing = True
            
            try:
                logger.info("Starting driver initialization...")
                
                # Clean up any existing sessions
                self._kill_existing_chrome_processes()
                time.sleep(2)
                
                # Clean up old profiles and create new unique one
                self._cleanup_profile_directories()
                self.chrome_profile_path = self._create_unique_profile_path()
                
                chrome_options = Options()
                chrome_options.add_argument(f"--user-data-dir={self.chrome_profile_path}")
                chrome_options.add_argument("--no-sandbox")
                chrome_options.add_argument("--disable-dev-shm-usage")
                chrome_options.add_argument("--disable-blink-features=AutomationControlled")
                chrome_options.add_argument("--remote-debugging-port=0")
                chrome_options.add_argument("--disable-web-security")
                chrome_options.add_argument("--disable-features=VizDisplayCompositor")
                chrome_options.add_argument("--disable-background-timer-throttling")
                chrome_options.add_argument("--disable-backgrounding-occluded-windows")
                chrome_options.add_argument("--disable-renderer-backgrounding")
                chrome_options.add_argument("--disable-extensions")
                chrome_options.add_argument("--disable-plugins")
                chrome_options.add_argument("--disable-default-apps")
                chrome_options.add_argument("--no-first-run")
                chrome_options.add_argument("--disable-background-networking")
                chrome_options.add_argument("--disable-gpu")
                chrome_options.add_argument("--disable-software-rasterizer")
                chrome_options.add_argument("--disable-logging")
                chrome_options.add_argument("--log-level=3")
                chrome_options.add_argument("--silent")
                chrome_options.add_argument("--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36")
                chrome_options.add_experimental_option("excludeSwitches", ["enable-automation", "enable-logging"])
                chrome_options.add_experimental_option('useAutomationExtension', False)
                
                # Create profile directory
                os.makedirs(self.chrome_profile_path, exist_ok=True)
                
                # Use Service object for driver path
                service = Service(ChromeDriverManager().install())
                self.driver = webdriver.Chrome(service=service, options=chrome_options)
                
                # Set window size and maximize
                self.driver.set_window_size(1920, 1080)
                self.driver.maximize_window()
                
                # Execute script to hide webdriver detection
                self.driver.execute_script(
                    "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
                )
                
                # Set implicit wait
                self.driver.implicitly_wait(10)
                
                logger.info(f"Driver initialized successfully with profile: {self.chrome_profile_path}")
                return True
                
            except Exception as e:
                logger.error(f"Error initializing driver: {str(e)}")
                if self.driver:
                    try:
                        self.driver.quit()
                    except:
                        pass
                    self.driver = None
                return False
            finally:
                self.is_initializing = False
    
    def _check_whatsapp_logged_in(self):
        """Check multiple selectors to determine if logged in to WhatsApp Web"""
        if not self.driver:
            return False
            
        # Multiple selectors to check for logged-in state
        logged_in_selectors = [
            "[data-testid='chat-list']",           # Main chat list
            "div[data-testid='chat-list']",        # Alternative chat list
            "#pane-side",                          # Side panel with chats
            "[data-testid='search']",              # Search box (appears when logged in)
            "div[role='textbox'][data-tab='3']",   # Message input area
            "._2YdJy",                             # Legacy chat list selector
            ".zoWT4",                              # Another legacy selector
            "[title='Search or start new chat']",  # Search input
            "span[data-testid='default-user']",    # User avatar
            "div[data-testid='conversation-compose-box-input']", # Message compose box
        ]
        
        qr_selectors = [
            "[data-testid='qr-code']",
            "div[data-ref]",  # QR code container
            "canvas",         # QR code canvas
        ]
        
        loading_selectors = [
            "[data-testid='intro-md-beta-logo-dark']",
            "[data-testid='intro-md-beta-logo-light']",
            ".landing-header",
            "._3dqpi",
        ]
        
        try:
            # Check for QR code first
            for selector in qr_selectors:
                elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                if elements:
                    logger.info(f"QR code detected with selector: {selector}")
                    return "qr_required"
            
            # Check for loading state
            for selector in loading_selectors:
                elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                if elements:
                    logger.info(f"Loading state detected with selector: {selector}")
                    return "loading"
            
            # Check for logged-in state
            for selector in logged_in_selectors:
                elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                if elements:
                    logger.info(f"Logged in detected with selector: {selector}")
                    self.is_logged_in = True
                    return "connected"
            
            # Check page source for additional indicators
            page_source = self.driver.page_source
            if "Type a message" in page_source or "Search or start new chat" in page_source:
                logger.info("Logged in detected from page source")
                self.is_logged_in = True
                return "connected"
            
            if "Loading..." in page_source or "loading" in page_source.lower():
                return "loading"
                
            return "unknown"
            
        except Exception as e:
            logger.error(f"Error checking login status: {str(e)}")
            return "error"
    
    def get_status(self):
        """Get current WhatsApp connection status - Thread safe with caching"""
        with self._operation_lock:
            # Cache status for 3 seconds to prevent multiple simultaneous requests
            current_time = time.time()
            if current_time - self.last_status_check < 3:
                return self.cached_status
            
            try:
                if not self.driver:
                    status = {"status": "disconnected", "message": "Driver not initialized"}
                    self.cached_status = status
                    self.last_status_check = current_time
                    return status
                
                # Check if driver is still alive
                try:
                    current_url = self.driver.current_url
                    if not current_url or current_url == "data:,":
                        status = {"status": "blank_page", "message": "Browser showing blank page"}
                        self.cached_status = status
                        self.last_status_check = current_time
                        return status
                    if "web.whatsapp.com" not in current_url:
                        status = {"status": "not_on_whatsapp", "message": f"Not on WhatsApp Web: {current_url}"}
                        self.cached_status = status
                        self.last_status_check = current_time
                        return status
                except WebDriverException as e:
                    self.driver = None
                    self.is_logged_in = False
                    status = {"status": "disconnected", "message": f"Driver session expired: {str(e)}"}
                    self.cached_status = status
                    self.last_status_check = current_time
                    return status
                
                # Check WhatsApp login status
                login_status = self._check_whatsapp_logged_in()
                
                if login_status == "connected":
                    status = {"status": "connected", "message": "WhatsApp Web is connected"}
                elif login_status == "qr_required":
                    status = {"status": "qr_required", "message": "QR code scan required"}
                elif login_status == "loading":
                    status = {"status": "loading", "message": "WhatsApp Web is loading"}
                else:
                    status = {"status": "unknown", "message": "WhatsApp Web state unknown"}
                
                self.cached_status = status
                self.last_status_check = current_time
                return status
                        
            except Exception as e:
                logger.error(f"Error getting status: {str(e)}")
                status = {"status": "error", "message": str(e)}
                self.cached_status = status
                self.last_status_check = current_time
                return status
    
    def open_whatsapp_web(self):
        """Open WhatsApp Web and check login status - Thread safe"""
        with self._operation_lock:
            try:
                if not self.driver:
                    if not self.initialize_driver():
                        return False
                
                # Check if already on WhatsApp Web
                try:
                    current_url = self.driver.current_url
                    if "web.whatsapp.com" in current_url:
                        logger.info("Already on WhatsApp Web, checking status...")
                        # Reset cache to force fresh check
                        self.last_status_check = 0
                        status = self.get_status()
                        if status["status"] in ["connected", "qr_required"]:
                            return status["status"] == "connected"
                except:
                    pass
                
                logger.info("Navigating to WhatsApp Web...")
                self.driver.get("https://web.whatsapp.com/")
                
                # Wait for page to start loading
                time.sleep(5)
                
                # Check current URL after navigation
                current_url = self.driver.current_url
                logger.info(f"Current URL after navigation: {current_url}")
                
                if not current_url or current_url == "data:," or "web.whatsapp.com" not in current_url:
                    logger.error("Failed to navigate to WhatsApp Web")
                    return False
                
                # Wait for either QR code, chat list, or loading screen to appear with longer timeout
                try:
                    WebDriverWait(self.driver, 60).until(
                        lambda driver: 
                        driver.find_elements(By.CSS_SELECTOR, "[data-testid='qr-code']") or
                        driver.find_elements(By.CSS_SELECTOR, "[data-testid='chat-list']") or
                        driver.find_elements(By.CSS_SELECTOR, "#pane-side") or
                        driver.find_elements(By.CSS_SELECTOR, "[data-testid='search']") or
                        driver.find_elements(By.CSS_SELECTOR, "[data-testid='intro-md-beta-logo-dark']") or
                        driver.find_elements(By.CSS_SELECTOR, "[data-testid='intro-md-beta-logo-light']") or
                        driver.find_elements(By.CSS_SELECTOR, "#main") or
                        len(driver.page_source) > 5000  # Page has content
                    )
                    logger.info("WhatsApp Web page elements detected")
                    
                except TimeoutException:
                    logger.error("Timeout waiting for WhatsApp Web to load")
                    logger.info(f"Page source length: {len(self.driver.page_source)}")
                    logger.info(f"Page title: {self.driver.title}")
                    return False
                
                # Additional wait for dynamic content
                time.sleep(5)
                
                # Reset cache to force fresh status check
                self.last_status_check = 0
                
                # Check login status using improved detection
                login_status = self._check_whatsapp_logged_in()
                
                if login_status == "connected":
                    logger.info("Successfully connected to WhatsApp Web")
                    return True
                elif login_status == "qr_required":
                    logger.info("QR code scan required")
                    return False
                else:
                    logger.info(f"WhatsApp Web state: {login_status}")
                    return False
                    
            except Exception as e:
                logger.error(f"Error opening WhatsApp Web: {str(e)}")
                logger.info(f"Current URL: {self.driver.current_url if self.driver else 'No driver'}")
                return False
    
    def wait_for_login(self, timeout=300):
        """Wait for user to scan QR code and login"""
        try:
            logger.info("Waiting for QR code scan...")
            
            # Wait for any of the logged-in indicators
            WebDriverWait(self.driver, timeout).until(
                lambda driver: self._check_whatsapp_logged_in() == "connected"
            )
            
            self.is_logged_in = True
            # Reset cache
            self.last_status_check = 0
            logger.info("Successfully logged in to WhatsApp Web")
            return True
        except TimeoutException:
            logger.error("Timeout waiting for login")
            return False
        except Exception as e:
            logger.error(f"Login error: {str(e)}")
            return False
    
    def send_message(self, phone_number, message):
        """Send message to specific phone number"""
        with self._operation_lock:
            try:
                if not self.is_logged_in:
                    logger.error("Not logged in to WhatsApp Web")
                    return False
                
                # Format phone number (remove any non-digits and add country code if needed)
                clean_phone = ''.join(filter(str.isdigit, phone_number))
                if not clean_phone.startswith('91') and len(clean_phone) == 10:
                    clean_phone = '91' + clean_phone
                
                # Open chat with phone number
                chat_url = f"https://web.whatsapp.com/send?phone={clean_phone}"
                logger.info(f"Opening chat for: {clean_phone}")
                self.driver.get(chat_url)
                
                # Wait for chat to load with multiple selectors
                WebDriverWait(self.driver, 30).until(
                    lambda driver:
                    driver.find_elements(By.CSS_SELECTOR, "[data-testid='conversation-compose-box-input']") or
                    driver.find_elements(By.CSS_SELECTOR, "div[role='textbox'][data-tab='10']") or
                    driver.find_elements(By.CSS_SELECTOR, "div[contenteditable='true'][data-tab='10']")
                )
                
                # Find message input box with multiple selectors
                message_box = None
                selectors = [
                    "[data-testid='conversation-compose-box-input']",
                    "div[role='textbox'][data-tab='10']",
                    "div[contenteditable='true'][data-tab='10']",
                    "div[data-tab='10']"
                ]
                
                for selector in selectors:
                    elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    if elements:
                        message_box = elements[0]
                        break
                
                if not message_box:
                    logger.error("Could not find message input box")
                    return False
                
                # Clear any existing text and type message
                message_box.clear()
                message_box.send_keys(message)
                
                # Send message
                message_box.send_keys(Keys.ENTER)
                
                # Wait a bit to ensure message is sent
                time.sleep(2)
                
                logger.info(f"Message sent successfully to {phone_number}")
                return True
                
            except Exception as e:
                logger.error(f"Error sending message to {phone_number}: {str(e)}")
                return False
    
    def close(self):
        """Close the browser and clean up"""
        with self._initialization_lock:
            try:
                if self.driver:
                    self.driver.quit()
                    self.driver = None
                    self.is_logged_in = False
                    logger.info("Browser closed successfully")
                
                # Clean up profile directory
                if self.chrome_profile_path and os.path.exists(self.chrome_profile_path):
                    try:
                        time.sleep(2)  # Wait for Chrome to release files
                        shutil.rmtree(self.chrome_profile_path)
                        logger.info(f"Cleaned up profile directory: {self.chrome_profile_path}")
                    except Exception as e:
                        logger.warning(f"Could not clean up profile directory: {str(e)}")
                        
                # Reset cache
                self.last_status_check = 0
                self.cached_status = {"status": "disconnected", "message": "Driver not initialized"}
                        
            except Exception as e:
                logger.error(f"Error closing browser: {str(e)}")
    
    def restart_driver(self):
        """Restart the driver with a fresh session"""
        logger.info("Restarting driver...")
        self.close()
        time.sleep(3)
        self._kill_existing_chrome_processes()
        time.sleep(2)
        return self.initialize_driver()
    
    def take_screenshot(self, filename="whatsapp_debug.png"):
        """Take a screenshot for debugging"""
        try:
            if self.driver:
                self.driver.save_screenshot(filename)
                logger.info(f"Screenshot saved as {filename}")
                return True
        except Exception as e:
            logger.error(f"Error taking screenshot: {str(e)}")
        return False
    
    def __del__(self):
        """Cleanup when object is destroyed"""
        self.close()


# Global automation instance
whatsapp_automation = WhatsAppAutomation()
