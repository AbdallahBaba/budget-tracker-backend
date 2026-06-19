"""
Recurring Transaction Processor
Processes recurring transactions and generates new entries
Should be run as a scheduled task (daily)
"""
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database import get_db_connection
from datetime import date, timedelta
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def process_recurring():
    """Process all recurring transactions and generate new entries"""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    today = date.today().isoformat()
    
    try:
        # Get all active recurring transactions
        cursor.execute("""
            SELECT * FROM recurring_transactions
            WHERE (end_date IS NULL OR end_date >= %s)
              AND (last_generated IS NULL OR last_generated < %s)
        """, (today, today))
        
        recurring = cursor.fetchall()
        processed_count = 0
        
        for r in recurring:
            should_generate = False
            last = r["last_generated"]
            
            if last is None:
                should_generate = True
            else:
                freq = r["frequency"]
                last_dt = date.fromisoformat(str(last))
                today_dt = date.today()
                
                if freq == "daily" and (today_dt - last_dt).days >= 1:
                    should_generate = True
                elif freq == "weekly" and (today_dt - last_dt).days >= 7:
                    should_generate = True
                elif freq == "monthly" and (today_dt.year != last_dt.year or today_dt.month != last_dt.month):
                    should_generate = True
                elif freq == "yearly" and today_dt.year != last_dt.year:
                    should_generate = True
            
            if should_generate:
                try:
                    if r["type"] == "income":
                        cursor.execute("""
                            INSERT INTO incomes (user_id, category_id, amount, source, date, note)
                            VALUES (%s, %s, %s, %s, %s, %s)
                        """, (r["user_id"], r["category_id"], r["amount"], 
                              f"Recurring: {r['description']}", today, r["description"]))
                    else:
                        cursor.execute("""
                            INSERT INTO expenses (user_id, category_id, amount, date, note)
                            VALUES (%s, %s, %s, %s, %s)
                        """, (r["user_id"], r["category_id"], r["amount"], today, r["description"]))
                    
                    # Update last_generated
                    cursor.execute(
                        "UPDATE recurring_transactions SET last_generated = %s WHERE id = %s",
                        (today, r["id"])
                    )
                    conn.commit()
                    processed_count += 1
                    logger.info(f"Processed recurring transaction: {r['id']}")
                except Exception as e:
                    logger.error(f"Error processing recurring transaction {r['id']}: {e}")
                    conn.rollback()
        
        logger.info(f"Processed {processed_count} recurring transactions")
        return processed_count
    
    except Exception as e:
        logger.error(f"Error in process_recurring: {e}")
        raise
    finally:
        cursor.close()
        conn.close()

if __name__ == "__main__":
    process_recurring()
