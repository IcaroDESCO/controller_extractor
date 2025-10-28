#!/usr/bin/env python3
"""
Scheduled Transaction Extraction Script
Runs daily to populate transactions table with latest data from Plaid
"""

import os
import sys
from datetime import datetime, timedelta
from typing import List, Dict, Any

# Add current directory to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from aws_secrets import secrets_manager
from supabase_setup import SupabaseDatabase
from supabase_rest import SupabaseREST
from transaction_extractor import TransactionExtractor

def main():
    """Main extraction function."""
    print(f"🔄 Starting scheduled transaction extraction at {datetime.now()}")
    
    try:
        # Initialize database connection
        SUPABASE_DB_URL = secrets_manager.get_database_url()
        if not SUPABASE_DB_URL:
            print("❌ No database URL found")
            return
        
        # Try PostgreSQL first, fallback to REST API
        try:
            db = SupabaseDatabase(connection_string=SUPABASE_DB_URL)
            print("✅ Connected to Supabase via PostgreSQL")
        except Exception as e:
            print(f"⚠️ PostgreSQL failed, trying REST API: {e}")
            supabase_url = secrets_manager.get_supabase_url()
            supabase_key = secrets_manager.get_supabase_service_role_key()
            db = SupabaseREST(project_url=supabase_url, service_role_key=supabase_key)
            print("✅ Connected to Supabase via REST API")
        
        # Initialize transaction extractor
        extractor = TransactionExtractor()
        
        # Get all agencies and their banks
        agencies = db.list_agencies()
        total_transactions = 0
        
        for agency in agencies:
            agency_id = agency['id']
            print(f"\n📊 Processing agency: {agency_id}")
            
            banks = db.get_agency_banks(agency_id)
            if not banks:
                print(f"   ⚠️ No banks connected for agency {agency_id}")
                continue
            
            for bank in banks:
                bank_id = bank['id']
                institution_name = bank['institution_name']
                access_token = bank['access_token']
                
                print(f"   🏦 Processing bank: {institution_name}")
                
                try:
                    # Add access token to extractor
                    extractor.add_access_token(agency_id, access_token, bank['item_id'])
                    
                    # Get transactions (last 90 days to be safe)
                    transactions = extractor.get_transactions(agency_id, days_back=90)
                    
                    if transactions:
                        # Store transactions in database
                        stored_count = db.upsert_transactions(bank_id, transactions)
                        total_transactions += stored_count
                        print(f"   ✅ Stored {stored_count} transactions for {institution_name}")
                    else:
                        print(f"   ⚠️ No transactions found for {institution_name}")
                        
                except Exception as e:
                    print(f"   ❌ Error processing {institution_name}: {e}")
        
        print(f"\n🎉 Extraction complete! Total transactions processed: {total_transactions}")
        
    except Exception as e:
        print(f"❌ Extraction failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
