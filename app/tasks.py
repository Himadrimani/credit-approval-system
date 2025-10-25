# app/tasks.py
from celery import shared_task
import pandas as pd
from .models import Customer, Loan
from .utils import calc_approved_limit, calc_emi
from decimal import Decimal
from django.utils.dateparse import parse_date

@shared_task
def ingest_initial_data(customers_path='data/customer_data.xlsx', loans_path='data/loan_data.xlsx'):
    # customers
    df = pd.read_excel(customers_path)
    for _, r in df.iterrows():
        cid = int(r['customer_id'])
        monthly_salary = Decimal(r.get('monthly_salary', 0))
        approved = calc_approved_limit(monthly_salary)
        cust, _ = Customer.objects.update_or_create(
            customer_id=cid,
            defaults={
                'first_name': str(r.get('first_name','')),
                'last_name': str(r.get('last_name','')),
                'phone_number': str(r.get('phone_number','')),
                'monthly_salary': monthly_salary,
                'approved_limit': approved,
            }
        )
    # loans
    df2 = pd.read_excel(loans_path)
    for _, r in df2.iterrows():
        cid = int(r.get('customer id') or r.get('customer_id'))
        try:
            cust = Customer.objects.get(customer_id=cid)
        except Customer.DoesNotExist:
            continue
        loan_id = int(r.get('loan id') or r.get('loan_id') or 0)
        loan_amount = Decimal(r.get('loan amount') or 0)
        tenure = int(r.get('tenure') or 0)
        interest_rate = float(r.get('interest rate') or 0)
        monthly_repayment = calc_emi(float(loan_amount), interest_rate, tenure)
        start_date = None
        end_date = None
        try:
            if r.get('start date'):
                start_date = parse_date(str(r.get('start date')))
            if r.get('end date'):
                end_date = parse_date(str(r.get('end date')))
        except:
            pass
        Loan.objects.update_or_create(
            loan_id=loan_id,
            defaults={
                'customer': cust,
                'loan_amount': loan_amount,
                'tenure': tenure,
                'interest_rate': Decimal(str(interest_rate)),
                'monthly_repayment': Decimal(str(monthly_repayment)),
                'emis_paid_on_time': int(r.get('EMIs paid on time') or r.get('EMIs paid on time',0) or 0),
                'start_date': start_date,
                'end_date': end_date,
                'is_active': True,
            }
        )
    # update customer current debt
    for cust in Customer.objects.all():
        total_debt = sum([l.loan_amount for l in cust.loans.filter(is_active=True)]) or 0
        cust.current_debt = total_debt
        cust.save()
    return "done"

