"""CRM integration workflows — bi-directional sync patterns."""
import csv
import json
from pathlib import Path
from datetime import datetime


class SalesforceSync:
    """Salesforce CRM integration patterns."""
    
    SALESFORCE_FIELDS = [
        "Id", "Name", "AccountId", "OwnerId", "StageName",
        "Amount", "CloseDate", "LeadSource", "Description"
    ]
    
    STAGE_MAPPING = {
        "identified": "Open - Not Contacted",
        "researched": "Working - Contacted",
        "connected": "Working - Contacted",
        "messaged": "Working - Contacted",
        "replied": "Qualified",
        "call_booked": "Qualified",
        "call_completed": "Proposal",
        "opportunity": "Proposal",
        "proposal": "Negotiation",
        "negotiation": "Closed Won",
        "closed_won": "Closed Won",
        "closed_lost": "Closed Lost",
    }
    
    def __init__(self, export_dir: str = "data/crm"):
        self.export_dir = Path(export_dir)
        self.export_dir.mkdir(parents=True, exist_ok=True)
    
    def export_opportunities(self, deals: list) -> str:
        """Export deals to Salesforce-compatible CSV."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = self.export_dir / f"salesforce_opportunities_{timestamp}.csv"
        
        with open(output_path, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=[
                "Company", "Contact", "Title", "Email", "Phone",
                "Stage", "LeadSource", "Description", "Amount"
            ])
            writer.writeheader()
            
            for deal in deals:
                writer.writerow({
                    "Company": deal.get("company", ""),
                    "Contact": deal.get("contact", ""),
                    "Title": deal.get("title", ""),
                    "Email": deal.get("email", ""),
                    "Phone": deal.get("phone", ""),
                    "Stage": self.STAGE_MAPPING.get(deal.get("stage", "identified"), "Open - Not Contacted"),
                    "LeadSource": "AI Swarm",
                    "Description": deal.get("notes", ""),
                    "Amount": deal.get("amount", 0),
                })
        
        return str(output_path)
    
    def import_leads(self, csv_path: str) -> list:
        """Import leads from Salesforce export."""
        leads = []
        with open(csv_path, "r") as f:
            reader = csv.DictReader(f)
            for row in reader:
                leads.append({
                    "company": row.get("Company", ""),
                    "contact": row.get("Contact", ""),
                    "title": row.get("Title", ""),
                    "email": row.get("Email", ""),
                    "stage": row.get("Stage", "Open - Not Contacted"),
                })
        return leads


class HubSpotSync:
    """HubSpot CRM integration patterns."""
    
    HUBSPOT_FIELDS = [
        "Email", "First Name", "Last Name", "Company", "Title",
        "Phone", "Lifecycle Stage", "Lead Status"
    ]
    
    LIFECYCLE_MAPPING = {
        "identified": "Lead",
        "researched": "Lead",
        "connected": "Lead",
        "messaged": "Lead",
        "replied": "Marketing Qualified Lead",
        "call_booked": "Sales Qualified Lead",
        "call_completed": "Opportunity",
        "opportunity": "Opportunity",
        "proposal": "Opportunity",
        "negotiation": "Opportunity",
        "closed_won": "Customer",
        "closed_lost": "Evangelist",
    }
    
    def __init__(self, export_dir: str = "data/crm"):
        self.export_dir = Path(export_dir)
        self.export_dir.mkdir(parents=True, exist_ok=True)
    
    def export_contacts(self, contacts: list) -> str:
        """Export contacts to HubSpot-compatible CSV."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = self.export_dir / f"hubspot_contacts_{timestamp}.csv"
        
        with open(output_path, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=self.HUBSPOT_FIELDS)
            writer.writeheader()
            
            for contact in contacts:
                name_parts = contact.get("contact", "").split()
                first_name = name_parts[0] if name_parts else ""
                last_name = " ".join(name_parts[1:]) if len(name_parts) > 1 else ""
                
                writer.writerow({
                    "Email": contact.get("email", ""),
                    "First Name": first_name,
                    "Last Name": last_name,
                    "Company": contact.get("company", ""),
                    "Title": contact.get("title", ""),
                    "Phone": contact.get("phone", ""),
                    "Lifecycle Stage": self.LIFECYCLE_MAPPING.get(contact.get("stage", "identified"), "Lead"),
                    "Lead Status": "New",
                })
        
        return str(output_path)
