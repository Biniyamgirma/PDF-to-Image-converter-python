import os
import logging
from typing import List, Tuple
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
from PIL import Image
import io

# Set up logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

class PDFImageProcessor:
    def __init__(self, dpi: int = 300):
        self.dpi = dpi
        
    def process_pdf(self, pdf_data: bytes, crop_regions: List[Tuple[int, int, int, int]]) -> List[bytes]:
        """Process PDF and return cropped images as bytes"""
        try:
            import fitz  # PyMuPDF
            images = []
            
            # Open PDF from bytes
            doc = fitz.open(stream=pdf_data, filetype="pdf")
            
            # Convert first page only
            page = doc[0]
            mat = fitz.Matrix(self.dpi/72, self.dpi/72)
            pix = page.get_pixmap(matrix=mat)
            
            # Convert to PIL Image
            img_data = pix.tobytes("ppm")
            source_image = Image.open(io.BytesIO(img_data))
            doc.close()
            
            # Process crops
            output_images = []
            for crop_region in crop_regions:
                cropped_image = source_image.crop(crop_region)
                
                # Convert to bytes
                img_byte_arr = io.BytesIO()
                if cropped_image.mode in ('RGBA', 'P'):
                    cropped_image = cropped_image.convert('RGB')
                cropped_image.save(img_byte_arr, format='JPEG', quality=95)
                output_images.append(img_byte_arr.getvalue())
            
            return output_images[:2]
            
        except ImportError:
            raise RuntimeError("PyMuPDF is required. Install with: pip install PyMuPDF")
        except Exception as e:
            raise RuntimeError(f"PDF processing failed: {str(e)}")

class TelegramPDFBot:
    def __init__(self, token: str):
        self.token = token
        self.processor = PDFImageProcessor(dpi=300)
        
        # Define your crop regions here
        self.crop_regions = [
            (100, 100, 500, 400),   # Crop region 1
            (50, 300, 600, 800)     # Crop region 2
        ]
    
    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Send welcome message when user sends /start"""
        welcome_text = """
🤖 **PDF to Image Converter Bot**

Send me a single-page PDF file and I'll convert it to 2 cropped images!

**Features:**
• Convert PDF to high-quality JPEG
• Automatic cropping of specific regions
• Fast processing

Just send me a PDF file and wait for the results!
        """
        await update.message.reply_text(welcome_text, parse_mode='Markdown')
    
    async def help_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Send help message"""
        help_text = """
**How to use:**
1. Send a single-page PDF document
2. The bot will automatically process it
3. You'll receive 2 cropped images

**Note:** Only single-page PDFs are supported.
        """
        await update.message.reply_text(help_text, parse_mode='Markdown')
    
    async def handle_pdf(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle incoming PDF documents"""
        try:
            # Send processing message
            processing_msg = await update.message.reply_text(" Processing your PDF...")
            
            # Get PDF file
            document = update.message.document
            
            # Check if it's a PDF
            if not document.mime_type == 'application/pdf':
                await update.message.reply_text("❌ Please send a PDF file.")
                return
            
            # Download PDF
            pdf_file = await document.get_file()
            pdf_bytes = await pdf_file.download_as_bytearray()
            
            # Process PDF
            images = self.processor.process_pdf(bytes(pdf_bytes), self.crop_regions)
            
            # Delete processing message
            await processing_msg.delete()
            
            # Send images
            await update.message.reply_text("✅ Processing complete! Sending images...")
            
            for i, img_bytes in enumerate(images):
                caption = f" Cropped Image {i+1}"
                await update.message.reply_photo(
                    photo=img_bytes,
                    caption=caption
                )
                
        except Exception as e:
            logger.error(f"Error processing PDF: {e}")
            await update.message.reply_text(f"❌ Error processing PDF: {str(e)}")
    
    async def error_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle errors"""
        logger.error(f"Update {update} caused error {context.error}")
        try:
            await update.message.reply_text("❌ An error occurred. Please try again.")
        except:
            pass
    
    def run(self):
        """Start the bot"""
        # Create application
        application = Application.builder().token(self.token).build()
        
        # Add handlers
        application.add_handler(CommandHandler("start", self.start))
        application.add_handler(CommandHandler("help", self.help_command))
        application.add_handler(MessageHandler(filters.Document.PDF, self.handle_pdf))
        application.add_error_handler(self.error_handler)
        
        # Start bot
        logger.info("Bot is running...")
        application.run_polling()

# Advanced version with configurable crop regions
# class AdvancedPDFBot(TelegramPDFBot):
#     def __init__(self, token: str):
#         super().__init__(token)
#         self.user_sessions = {}  # Store user crop preferences
    
#     async def set_crop(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
#         """Allow users to set custom crop regions"""
#         try:
#             # Example: /setcrop 100,100,500,400 50,300,600,800
#             if len(context.args) != 8:
#                 await update.message.reply_text(
#                     "Usage: /setcrop x1 y1 x2 y2 x1 y1 x2 y2\n"
#                     "Example: /setcrop 100 100 500 400 50 300 600 800"
#                 )
#                 return
            
#             # Parse coordinates
#             coords = [int(arg) for arg in context.args]
#             crop1 = tuple(coords[0:4])
#             crop2 = tuple(coords[4:8])
            
#             # Store for user
#             user_id = update.message.from_user.id
#             self.user_sessions[user_id] = [crop1, crop2]
            
#             await update.message.reply_text("✅ Crop regions updated!")
            
#         except ValueError:
#             await update.message.reply_text("❌ Please provide valid numbers for coordinates.")
#         except Exception as e:
#             await update.message.reply_text(f"❌ Error: {str(e)}")

# Configuration
def main():
    """Main function to run the bot"""
    # Get bot token from environment variable
    BOT_TOKEN = os.getenv("TELEGRAM_TOKEN")
    print(BOT_TOKEN)

    if not BOT_TOKEN:
        print("Error: TELEGRAM_BOT_TOKEN eis not Provided in environment variables.")
        print("Get your token from @BotFather and try fixing the bug")
        return
    
    # Create and run bot
    bot = TelegramPDFBot(BOT_TOKEN)
    bot.run()

if __name__ == '__main__':
    main()