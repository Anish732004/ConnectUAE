import pandas as pd
import numpy as np
import random
from faker import Faker
from datetime import datetime, timedelta
import os

def generate_data():
    # Initialize Faker and seed
    fake = Faker()
    Faker.seed(42)
    np.random.seed(42)
    random.seed(42)

    # Create data directory
    if not os.path.exists('data'):
        os.makedirs('data')

    # Constants
    NUM_SUBSCRIBERS = 5000
    NUM_USAGE = 50000
    NUM_BILLING = 15000
    NUM_TICKETS = 6000
    NUM_OUTAGES = 200

    # Date Range: Last 120 days
    END_DATE = datetime(2026, 1, 4)
    START_DATE = END_DATE - timedelta(days=120)

    print("Generating Subscribers...")
    # --- 1. SUBSCRIBERS ---
    cities = ['Dubai', 'Abu Dhabi', 'Sharjah', 'Ajman', 'Fujairah']
    city_weights = [0.35, 0.30, 0.20, 0.10, 0.05]
    plan_types = ['Prepaid', 'Postpaid']
    plan_names = ['Basic', 'Standard', 'Premium', 'Unlimited']
    statuses = ['Active', 'Suspended', 'Churned']

    subs = []
    for i in range(NUM_SUBSCRIBERS):
        sub_id = f"SUB_{i+1:05d}"
        city = random.choices(cities, weights=city_weights)[0]
        # Zones 1-8
        zone = f"Zone {random.randint(1, 8)}" 
        plan_type = random.choices(plan_types, weights=[0.6, 0.4])[0]
        
        # Plan logic
        if plan_type == 'Prepaid':
            monthly = random.randint(50, 150)
        else:
            monthly = random.randint(100, 500)
            
        plan_name = random.choices(plan_names, weights=[0.3, 0.35, 0.25, 0.1])[0]
        status = random.choices(statuses, weights=[0.85, 0.1, 0.05])[0]
        activation = fake.date_between(start_date='-2y', end_date='today')

        subs.append([sub_id, fake.name(), city, zone, plan_type, plan_name, monthly, activation, status])

    df_subs = pd.DataFrame(subs, columns=['subscriber_id', 'subscriber_name', 'city', 'zone', 'plan_type', 'plan_name', 'monthly_charge', 'activation_date', 'status'])

    # Inject Issues [cite: 111, 115]
    # Duplicates
    df_subs = pd.concat([df_subs, df_subs.sample(80)], ignore_index=True)
    # Inconsistent labels
    df_subs.loc[df_subs.sample(50).index, 'plan_type'] = 'prepaid' 
    df_subs.loc[df_subs.sample(50).index, 'city'] = 'AbuDhabi'

    df_subs.to_csv('data/subscribers.csv', index=False)

    print("Generating Usage Records...")
    # --- 2. USAGE RECORDS ---
    usage_data = []
    active_subs = df_subs['subscriber_id'].unique()

    for i in range(NUM_USAGE):
        uid = f"USE_{i+1:05d}"
        sid = random.choice(active_subs)
        u_date = fake.date_between(start_date=START_DATE, end_date=END_DATE)
        data_gb = round(random.uniform(0, 50), 2)
        voice = random.randint(0, 1000)
        sms = random.randint(0, 500)
        roam = 0 if random.random() > 0.05 else random.uniform(50, 500)
        addon = 0 if random.random() > 0.1 else random.uniform(10, 100)
        
        usage_data.append([uid, sid, u_date, data_gb, voice, sms, roam, addon])

    df_usage = pd.DataFrame(usage_data, columns=['usage_id', 'subscriber_id', 'usage_date', 'data_usage_gb', 'voice_minutes', 'sms_count', 'roaming_charges', 'addon_charges'])

    # Inject Issues [cite: 106, 119, 123]
    # Missing values
    df_usage.loc[df_usage.sample(500).index, 'data_usage_gb'] = np.nan
    # Outliers (Impossible Data)
    df_usage.loc[df_usage.sample(30).index, 'data_usage_gb'] = 600
    # Impossible dates
    df_usage.loc[df_usage.sample(10).index, 'usage_date'] = datetime(2020, 1, 1)

    df_usage.to_csv('data/usage_records.csv', index=False)

    print("Generating Billing...")
    # --- 3. BILLING ---
    billing_data = []
    for i in range(NUM_BILLING):
        bid = f"BILL_{i+1:05d}"
        sid = random.choice(active_subs)
        b_date = fake.date_between(start_date=START_DATE, end_date=END_DATE).replace(day=1)
        amount = random.uniform(50, 600)
        status = random.choices(['Paid', 'Overdue', 'Partial', 'Pending'], weights=[0.7, 0.15, 0.1, 0.05])[0]
        pay_date = b_date + timedelta(days=random.randint(1, 25)) if status == 'Paid' else None
        credit = 0 if random.random() > 0.05 else random.uniform(10, 50)
        
        billing_data.append([bid, sid, b_date, amount, status, pay_date, credit])

    df_bill = pd.DataFrame(billing_data, columns=['bill_id', 'subscriber_id', 'billing_month', 'bill_amount', 'payment_status', 'payment_date', 'credit_adjustment'])

    # Inject Issues [cite: 108, 121, 126]
    # Missing payment date for Paid
    paid_indices = df_bill[df_bill['payment_status'] == 'Paid'].index
    df_bill.loc[np.random.choice(paid_indices, 200, replace=False), 'payment_date'] = np.nan
    # High bill amount
    df_bill.loc[df_bill.sample(20).index, 'bill_amount'] = 5500
    # Negative bill
    df_bill.loc[df_bill.sample(5).index, 'bill_amount'] = -100

    df_bill.to_csv('data/billing.csv', index=False)

    print("Generating Tickets...")
    # --- 4. TICKETS ---
    ticket_data = []
    channels = ['App', 'Call Center', 'Retail Store', 'Online Chat']
    cats = ['Network Issue', 'Billing Query', 'Technical Support', 'Plan Change', 'Complaint']
    priorities = ['Low', 'Medium', 'High', 'Critical']
    t_statuses = ['Open', 'In Progress', 'Resolved', 'Escalated']

    for i in range(NUM_TICKETS):
        tid = f"TKT_{i+1:05d}"
        sid = random.choice(active_subs)
        t_date = fake.date_between(start_date=START_DATE, end_date=END_DATE)
        channel = random.choices(channels, weights=[0.3, 0.4, 0.1, 0.2])[0]
        cat = random.choices(cats, weights=[0.35, 0.25, 0.20, 0.12, 0.08])[0]
        priority = random.choice(priorities)
        stat = random.choices(t_statuses, weights=[0.1, 0.2, 0.65, 0.05])[0]
        
        sla = 24 if priority == 'Critical' else 48
        res_date = t_date + timedelta(hours=random.randint(1, 72)) if stat == 'Resolved' else None
        
        ticket_data.append([tid, sid, t_date, channel, cat, priority, stat, res_date, sla])

    df_tkt = pd.DataFrame(ticket_data, columns=['ticket_id', 'subscriber_id', 'ticket_date', 'ticket_channel', 'ticket_category', 'priority', 'status', 'resolution_date', 'sla_target_hours'])

    # Inject Issues [cite: 109, 118, 124]
    # Missing resolution date for Resolved
    res_indices = df_tkt[df_tkt['status'] == 'Resolved'].index
    df_tkt.loc[np.random.choice(res_indices, 100, replace=False), 'resolution_date'] = np.nan
    # Inconsistent labels
    df_tkt.loc[df_tkt.sample(50).index, 'status'] = 'resolved'
    # Impossible dates (Resolved before Open)
    df_tkt.loc[df_tkt.sample(15).index, 'resolution_date'] = datetime(2025, 1, 1)

    df_tkt.to_csv('data/tickets.csv', index=False)

    print("Generating Network Outages...")
    # --- 5. NETWORK OUTAGES ---
    outage_data = []
    outage_types = ['Planned Maintenance', 'Equipment Failure', 'Power Outage', 'Fiber Cut', 'Weather']

    for i in range(NUM_OUTAGES):
        oid = f"OUT_{i+1:03d}"
        zone = f"Zone {random.randint(1, 8)}"
        city = random.choice(cities)
        o_date = fake.date_between(start_date=START_DATE, end_date=END_DATE)
        start_time = datetime.combine(o_date, fake.time_object())
        duration = random.randint(15, 300)
        end_time = start_time + timedelta(minutes=duration)
        o_type = random.choices(outage_types, weights=[0.25, 0.35, 0.20, 0.15, 0.05])[0]
        
        outage_data.append([oid, zone, city, o_date, start_time, end_time, duration, o_type])

    df_out = pd.DataFrame(outage_data, columns=['outage_id', 'zone', 'city', 'outage_date', 'outage_start_time', 'outage_end_time', 'outage_duration_mins', 'outage_type'])

    # Inject Issues [cite: 110, 122]
    # Missing duration
    df_out.loc[df_out.sample(10).index, 'outage_duration_mins'] = np.nan
    # Outliers
    df_out.loc[df_out.sample(10).index, 'outage_duration_mins'] = 2000

    df_out.to_csv('data/network_outages.csv', index=False)

    print("Data Generation Complete. Files saved to /data.")

if __name__ == "__main__":
    generate_data()