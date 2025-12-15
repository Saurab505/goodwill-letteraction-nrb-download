import os
import traceback
from pathlib import Path
from datetime import datetime

import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders

from qrlib.QRUtils import get_secret
from qrlib.QRComponent import QRComponent

class EmailComponent(QRComponent):
    def __init__(self):
        super().__init__()
        self.subject = ''
        self.body = ''
        self.recipients = []
        self.sending_file_list = []
        self.emailcred = get_secret('email_cred')
        self.account = None
        self.password = None
        self.server = None
        self.port = None

    def set_smtp_creds(self):
        logger = self.run_item.logger
        logger.info("Setting required creds")
        self.account = self.emailcred.get('email')
        self.server = self.emailcred.get('server')
        self.port = self.emailcred.get('port')
        self.host = self.emailcred.get('host')
        try:
            self.password = self.emailcred.get('password')
        except:
            self.password = None

    def get_reciepents(self):
        logger = self.run_item.logger
        logger.info("Getting recievers email")
        self.recipients = str(self.emailcred.get('recipients')).split(',')
        logger.info(self.recipients)

    def authmail_and_send(self):
        """
        Connects to the SMTP server using smtplib and sends the email.
        """
        logger = self.run_item.logger
        logger.info('SMTP connection started using smtplib')
        
        try:
            # Create a secure SSL context if needed, but starttls is generally preferred
            server = smtplib.SMTP(self.host, self.port, timeout=30)
            
            # Start TLS for security
            server.ehlo()
            if server.has_extn('STARTTLS'):
                logger.info("Starting TLS...")
                server.starttls()
                server.ehlo() 

            server.login(self.account, self.password)
            logger.info("SMTP Login successful!")

            msg = MIMEMultipart()
            msg['From'] = self.account
            msg['To'] = ", ".join(self.recipients)
            msg['Subject'] = self.subject
            
            msg.attach(MIMEText(self.body, 'html'))
            
            for file_path in self.sending_file_list:
                try:
                    with open(file_path, "rb") as attachment:
                        part = MIMEBase("application", "octet-stream")
                        part.set_payload(attachment.read())
                    encoders.encode_base64(part)
                    part.add_header(
                        "Content-Disposition",
                        f"attachment; filename= {os.path.basename(file_path)}",
                    )
                    msg.attach(part)
                    logger.info(f"Successfully attached file: {file_path}")
                except Exception as e:
                    logger.error(f"Could not attach file {file_path}: {e}")

            server.send_message(msg)
            logger.info(" Mail Sent Successfully to all recipients.")
            
            server.quit()

        except Exception as e:
            logger.error(f"L smtplib email failed: {e}")
            logger.error(traceback.format_exc())
            # Optionally re-raise or handle the exception as needed
            raise e

    def initiate_connection(self):
        logger = self.run_item.logger
        logger.info("Initiating connection setting")
        self.set_smtp_creds()
        self.get_reciepents()
        
        
    def send_action_failed_mail(self, action: dict, error_message: str):
          """
          Sends an email notification when a specific action fails.
          """
          try:
              logger = self.run_item.logger
              logger.info(f"Sending action failed mail for action: {action.get('id')}")

              self.initiate_connection()

              subject = f"Action Failed: {action.get('action', 'Unknown Action')} for Account {action.get('acct_number', 'N/A')}"

              body = f"""
                  <p>Dear Team,</p>
                  <p>The following action has failed when Executing through BOT, Please find the details below:</p>
                  <ul>
                      <li><strong>Action ID:</strong> {action.get('id', 'N/A')}</li>
                      <li><strong>Action Type:</strong> {action.get('action', 'N/A')}</li>
                      <li><strong>Account Number:</strong> {action.get('acct_number', 'N/A')}</li>
                      <li><strong>Chalani Number:</strong> {action.get('chalani_no', 'N/A')}</li>
                  </ul>
                  <p><strong>Error Details:</strong></p>
                  <pre style="background-color: #f8d7da; color: #721c24; padding: 10px; border: 1px solid #f5c6cb; border-radius: 5px;">{error_message}</pre>
                  <p>Please review and take necessary action.</p>
                  <p><em>This is an automated alert.</em></p>
              """
              self.subject = subject
              self.body = body
              # Reset attachments list for this specific email
              self.sending_file_list = []

              self.authmail_and_send()
              logger.info("Action failed email sent successfully")
              return True
          except Exception as e:
              logger.error(f"Failed to send action failed email: {str(e)}")
              logger.error(traceback.format_exc())
              return False
          
    def send_letteraction_summary(self, summary_data):
        """
        Send email summary of letter actions that were processed
        """
        try:
            logger = self.run_item.logger
            logger.info("Sending Letter Action Summary Mail")

            self.initiate_connection()
            
            action_table_rows = ""
            success_count = 0
            failed_count = 0
            
            action_name_map = {
                'b': 'Block Account', 
                't': 'Total Freeze',
                'r': 'Release (Unfreeze)',
                'c': 'Credit Restriction',
                'i': 'Information'
            }
            
            if summary_data and isinstance(summary_data, list):
                for result in summary_data:
                    chalani_number = result.get('chalani_number', 'N/A')
                    account_number = result.get('account_number', 'N/A')
                    action_code = result.get('action', '').lower()
                    action_name = action_name_map.get(action_code, action_code if action_code else 'Unknown')
                    status = "Success" if result.get('message') == 'success' else "Failed"
                    response = result.get('response', 'N/A')
                    
                    if status == "Success":
                        success_count += 1
                        row_color = "#f0fff0" 
                    else:
                        failed_count += 1
                        row_color = "#fff0f0"  
                    
                    if response and len(str(response)) > 100:
                        response = str(response)[:100] + "..."
                    
                    action_table_rows += f"""<tr style="background-color: {row_color}">
                        <td>{chalani_number}</td>
                        <td>{account_number}</td>
                        <td>{action_name}</td>
                        <td>{status}</td>
                        <td>{response}</td>
                    </tr>"""
            
            total_actions = success_count + failed_count
            success_rate = (success_count / total_actions * 100) if total_actions > 0 else 0
            summary_html = f"""
                <p><strong>Summary:</strong></p>
                <ul>
                    <li>Total actions processed: {total_actions}</li>
                    <li>Successful actions: {success_count}</li>
                    <li>Failed actions: {failed_count}</li>
                    <li>Success rate: {success_rate:.2f}%</li>
                    <li>Processed at: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}</li>
                </ul>
            """
            
            action_table_html = f"""
                <table border="1" cellspacing="0" cellpadding="5" style="border-collapse: collapse; width: 100%;">
                    <thead>
                        <tr style="background-color: #f2f2f2;">
                            <th>Chalani Number</th>
                            <th>Account Number</th>
                            <th>Action</th>
                            <th>Status</th>
                            <th>Response</th>
                        </tr>
                    </thead>
                    <tbody>
                        {action_table_rows}
                    </tbody>
                </table>
            """ if action_table_rows else "<p>No account actions were performed.</p>"

            self.subject = f"Letter Action Process Completed - {success_count} Success, {failed_count} Failed"

            self.body = f'''
                <p>Dear Team,</p>

                <h3>Letter Action Report</h3>
                
                {summary_html}
                
                <h3>Detailed Action Results:</h3>
                {action_table_html}

                <p><em>This is an automated email. Please do not reply.</em></p>

                <p><strong>Thank you!</strong><br>
                Automated Letter Action System</p>
            '''
            # Reset attachments list for this specific email
            self.sending_file_list = []
            
            logger.info(f"Sending letter action summary with {total_actions} actions")
            self.authmail_and_send()
            logger.info("Letter action summary email sent successfully")
            return True
        except Exception as e:
            logger.error(f"Failed to send letter action summary email: {str(e)}")
            logger.error(traceback.format_exc())
            return False
        
    def send_action_failures_bulk(self, action_type: str, failed_actions: list):
        """
        Send a single email for all failed actions of a specific type.
        
        Args:
            action_type (str): The type of action that failed (e.g., 'account_block', 'statement_and_id')
            failed_actions (list): List of failed action dictionaries with details
        """
        logger = self.run_item.logger
        if len(failed_actions) == 0:
            logger.info(f"No failed actions to report for {action_type}. Skipping email.")
            return 

        try:
            logger.info(f"Sending bulk failure email for {action_type} with {len(failed_actions)} failed actions")

            self.initiate_connection()

            # Map action types to display names
            action_type_map = {
                'account_block': 'Account Block/Freeze',
                'statement_and_id': 'Statement and ID',
                'statement_fy_wise': 'Statement FY Wise',
                'ip_address': 'IP Address Report',
                'device_info': 'Device Info Report'
            }
            
            display_name = action_type_map.get(action_type, action_type.replace('_', ' ').title())

            # Create table rows for failed actions
            table_rows = ""
            for action in failed_actions:
                action_id = action.get('id', 'N/A')
                account_number = action.get('ticket_match', {}).get('account_number', 'N/A')
                chalani_number = action.get('ticket', {}).get('chalani_no', 'N/A')
                error_message = action.get('error_message', 'Unknown error')
                action_details = action.get('action_details', {})
                
                # Format action details for display
                details_str = ""
                if action_details:
                    details_list = []
                    for key, value in action_details.items():
                        if value:
                            details_list.append(f"{key}: {value}")
                    details_str = ", ".join(details_list) if details_list else "N/A"
                else:
                    details_str = "N/A"

                # Truncate error message if too long
                if len(str(error_message)) > 200:
                    error_message = str(error_message)[:200] + "..."

                table_rows += f"""
                    <tr style="background-color: #fff0f0;">
                        <td style="padding: 8px; border: 1px solid #ddd;">{action_id}</td>
                        <td style="padding: 8px; border: 1px solid #ddd;">{account_number}</td>
                        <td style="padding: 8px; border: 1px solid #ddd;">{chalani_number}</td>
                        <td style="padding: 8px; border: 1px solid #ddd;">{details_str}</td>
                        <td style="padding: 8px; border: 1px solid #ddd; color: #721c24;">{error_message}</td>
                    </tr>
                """

            # Create the HTML table
            table_html = f"""
                <table style="border-collapse: collapse; width: 100%; margin: 20px 0;">
                    <thead>
                        <tr style="background-color: #f2f2f2;">
                            <th style="padding: 12px; border: 1px solid #ddd; text-align: left;">Action ID</th>
                            <th style="padding: 12px; border: 1px solid #ddd; text-align: left;">Account Number</th>
                            <th style="padding: 12px; border: 1px solid #ddd; text-align: left;">Chalani Number</th>
                            <th style="padding: 12px; border: 1px solid #ddd; text-align: left;">Action Details</th>
                            <th style="padding: 12px; border: 1px solid #ddd; text-align: left;">Error Message</th>
                        </tr>
                    </thead>
                    <tbody>
                        {table_rows}
                    </tbody>
                </table>
            """

            self.subject = f"Action Failures: {display_name} - {len(failed_actions)} Failed Actions"

            self.body = f"""
                <p>Dear Team,</p>
                
                <p>The following <strong>{display_name}</strong> actions have failed during automated processing {len(failed_actions)} times:</p>
                
                {table_html}
                
                <p><strong>Summary:</strong></p>
                <ul>
                    <li>Action Type: {display_name}</li>
                    <li>Total Failed Actions: {len(failed_actions)}</li>
                    <li>Failed at: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}</li>
                </ul>
                
                <p>Please review the failed actions and take necessary corrective measures.</p>
                
                <p><em>This is an automated alert. Please do not reply.</em></p>
                
                <p><strong>Thank you!</strong><br>
                Automated Letter Action System</p>
            """
            # Reset attachments list for this specific email
            self.sending_file_list = []

            self.authmail_and_send()
            logger.info(f"Bulk failure email sent successfully for {action_type}")
            return True

        except Exception as e:
            logger.error(f"Failed to send bulk failure email for {action_type}: {str(e)}")
            logger.error(traceback.format_exc())
            return False


# import os
# import traceback
# from pathlib import Path
# from datetime import datetime
# from RPA.Email.ImapSmtp import ImapSmtp

# from qrlib.QRUtils import get_secret
# from qrlib.QRComponent import QRComponent

# class EmailComponent(QRComponent):
#     def __init__(self):
#         super().__init__()
#         self.subject = ''
#         self.body = ''
#         self.recipients = []
#         self.sending_file_list = []
#         self.emailcred = get_secret('email_cred')
#         self.account = None
#         self.password = None
#         self.server = None
#         self.port = None

#     def set_smtp_creds(self):
#         logger = self.run_item.logger
#         logger.info("Setting required creds")
#         self.account = self.emailcred.get('email')
#         self.server = self.emailcred.get('server')
#         self.port = self.emailcred.get('port')
#         try:
#             self.password = self.emailcred.get('password')
#         except:
#             self.password = None

#     def get_reciepents(self):
#         logger = self.run_item.logger
#         logger.info("Getting recievers email")
#         self.recipients = str(self.emailcred.get('recipients')).split(',')
#         logger.info(self.recipients)

#     def authmail_and_send(self):
#         logger = self.run_item.logger
#         """Call when send mail only"""
#         logger.info('SMTP connection started')
#         mail = ImapSmtp()
#         mail.authorize_smtp(account=self.account, password=self.password, smtp_server=self.server, smtp_port=self.port)
#         logger.info(f"SMTP connection established.")
#         logger.info(f"Mail sent process started.")
#         for i in self.recipients:
#             mail.send_message(
#                 sender=self.account,
#                 recipients=i,
#                 subject=self.subject,
#                 body=self.body,
#                 html=True,
#                 attachments=self.sending_file_list,
#             )
#             logger.info("Mail Sent Successfully.")

#     def initiate_connection(self):
#         logger = self.run_item.logger
#         logger.info("Initiating connection setting")
#         self.set_smtp_creds()
#         self.get_reciepents()
        

#     def send_action_failed_mail(self, action: dict, error_message: str):
#           """
#           Sends an email notification when a specific action fails.
#           """
#           try:
#               logger = self.run_item.logger
#               logger.info(f"Sending action failed mail for action: {action.get('id')}")

#               self.initiate_connection()

#               subject = f"Action Failed: {action.get('action', 'Unknown Action')} for Account {action.get('acct_number', 'N/A')}"

#               body = f"""
#                   <p>Dear Team,</p>
#                   <p>The following action has failed when Executing through BOT, Please find the details below:</p>
#                   <ul>
#                       <li><strong>Action ID:</strong> {action.get('id', 'N/A')}</li>
#                       <li><strong>Action Type:</strong> {action.get('action', 'N/A')}</li>
#                       <li><strong>Account Number:</strong> {action.get('acct_number', 'N/A')}</li>
#                       <li><strong>Chalani Number:</strong> {action.get('chalani_no', 'N/A')}</li>
#                   </ul>
#                   <p><strong>Error Details:</strong></p>
#                   <pre style="background-color: #f8d7da; color: #721c24; padding: 10px; border: 1px solid #f5c6cb; border-radius: 5px;">{error_message}</pre>
#                   <p>Please review and take necessary action.</p>
#                   <p><em>This is an automated alert.</em></p>
#               """
#               self.subject = subject
#               self.body = body

#               self.authmail_and_send()
#               logger.info("Action failed email sent successfully")
#               return True
#           except Exception as e:
#               logger.error(f"Failed to send action failed email: {str(e)}")
#               logger.error(traceback.format_exc())
#               return False
          
#     def send_letteraction_summary(self, summary_data):
#         """
#         Send email summary of letter actions that were processed
#         """
#         try:
#             logger = self.run_item.logger
#             logger.info("Sending Letter Action Summary Mail")

#             self.initiate_connection()
            
#             action_table_rows = ""
#             success_count = 0
#             failed_count = 0
            
#             action_name_map = {
#                 'b': 'Block Account', 
#                 't': 'Total Freeze',
#                 'r': 'Release (Unfreeze)',
#                 'c': 'Credit Restriction',
#                 'i': 'Information'
#             }
            
#             if summary_data and isinstance(summary_data, list):
#                 for result in summary_data:
#                     chalani_number = result.get('chalani_number', 'N/A')
#                     account_number = result.get('account_number', 'N/A')
#                     action_code = result.get('action', '').lower()
#                     action_name = action_name_map.get(action_code, action_code if action_code else 'Unknown')
#                     status = "Success" if result.get('message') == 'success' else "Failed"
#                     response = result.get('response', 'N/A')
                    
#                     if status == "Success":
#                         success_count += 1
#                         row_color = "#f0fff0" 
#                     else:
#                         failed_count += 1
#                         row_color = "#fff0f0"  
                    
#                     if response and len(str(response)) > 100:
#                         response = str(response)[:100] + "..."
                    
#                     action_table_rows += f"""<tr style="background-color: {row_color}">
#                         <td>{chalani_number}</td>
#                         <td>{account_number}</td>
#                         <td>{action_name}</td>
#                         <td>{status}</td>
#                         <td>{response}</td>
#                     </tr>"""
            
#             total_actions = success_count + failed_count
#             success_rate = (success_count / total_actions * 100) if total_actions > 0 else 0
#             summary_html = f"""
#                 <p><strong>Summary:</strong></p>
#                 <ul>
#                     <li>Total actions processed: {total_actions}</li>
#                     <li>Successful actions: {success_count}</li>
#                     <li>Failed actions: {failed_count}</li>
#                     <li>Success rate: {success_rate:.2f}%</li>
#                     <li>Processed at: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}</li>
#                 </ul>
#             """
            
#             action_table_html = f"""
#                 <table border="1" cellspacing="0" cellpadding="5" style="border-collapse: collapse; width: 100%;">
#                     <thead>
#                         <tr style="background-color: #f2f2f2;">
#                             <th>Chalani Number</th>
#                             <th>Account Number</th>
#                             <th>Action</th>
#                             <th>Status</th>
#                             <th>Response</th>
#                         </tr>
#                     </thead>
#                     <tbody>
#                         {action_table_rows}
#                     </tbody>
#                 </table>
#             """ if action_table_rows else "<p>No account actions were performed.</p>"

#             self.subject = f"Letter Action Process Completed - {success_count} Success, {failed_count} Failed"

#             self.body = f'''
#                 <p>Dear Team,</p>

#                 <h3>Letter Action Report</h3>
                
#                 {summary_html}
                
#                 <h3>Detailed Action Results:</h3>
#                 {action_table_html}

#                 <p><em>This is an automated email. Please do not reply.</em></p>

#                 <p><strong>Thank you!</strong><br>
#                 Automated Letter Action System</p>
#             '''
            
#             logger.info(f"Sending letter action summary with {total_actions} actions")
#             self.authmail_and_send()
#             logger.info("Letter action summary email sent successfully")
#             return True
#         except Exception as e:
#             logger.error(f"Failed to send letter action summary email: {str(e)}")
#             logger.error(traceback.format_exc())
#             return False
        
#     def send_action_failures_bulk(self, action_type: str, failed_actions: list):
#         """
#         Send a single email for all failed actions of a specific type.
        
#         Args:
#             action_type (str): The type of action that failed (e.g., 'account_block', 'statement_and_id')
#             failed_actions (list): List of failed action dictionaries with details
#         """
#         if len(failed_actions) == 0:
#             logger.info(f"No failed actions to report for {action_type}. Skipping email.")
#             return 

#         try:
#             logger = self.run_item.logger
#             logger.info(f"Sending bulk failure email for {action_type} with {len(failed_actions)} failed actions")

#             self.initiate_connection()

#             # Map action types to display names
#             action_type_map = {
#                 'account_block': 'Account Block/Freeze',
#                 'statement_and_id': 'Statement and ID',
#                 'statement_fy_wise': 'Statement FY Wise',
#                 'ip_address': 'IP Address Report',
#                 'device_info': 'Device Info Report'
#             }
            
#             display_name = action_type_map.get(action_type, action_type.replace('_', ' ').title())

#             # Create table rows for failed actions
#             table_rows = ""
#             for action in failed_actions:
#                 action_id = action.get('id', 'N/A')
#                 account_number = action.get('ticket_match', {}).get('acct_number', 'N/A')
#                 chalani_number = action.get('ticket', {}).get('chalani_no', 'N/A')
#                 error_message = action.get('error_message', 'Unknown error')
#                 action_details = action.get('action_details', {})
                
#                 # Format action details for display
#                 details_str = ""
#                 if action_details:
#                     details_list = []
#                     for key, value in action_details.items():
#                         if value:
#                             details_list.append(f"{key}: {value}")
#                     details_str = ", ".join(details_list) if details_list else "N/A"
#                 else:
#                     details_str = "N/A"

#                 # Truncate error message if too long
#                 if len(str(error_message)) > 200:
#                     error_message = str(error_message)[:200] + "..."

#                 table_rows += f"""
#                     <tr style="background-color: #fff0f0;">
#                         <td style="padding: 8px; border: 1px solid #ddd;">{action_id}</td>
#                         <td style="padding: 8px; border: 1px solid #ddd;">{account_number}</td>
#                         <td style="padding: 8px; border: 1px solid #ddd;">{chalani_number}</td>
#                         <td style="padding: 8px; border: 1px solid #ddd;">{details_str}</td>
#                         <td style="padding: 8px; border: 1px solid #ddd; color: #721c24;">{error_message}</td>
#                     </tr>
#                 """

#             # Create the HTML table
#             table_html = f"""
#                 <table style="border-collapse: collapse; width: 100%; margin: 20px 0;">
#                     <thead>
#                         <tr style="background-color: #f2f2f2;">
#                             <th style="padding: 12px; border: 1px solid #ddd; text-align: left;">Action ID</th>
#                             <th style="padding: 12px; border: 1px solid #ddd; text-align: left;">Account Number</th>
#                             <th style="padding: 12px; border: 1px solid #ddd; text-align: left;">Chalani Number</th>
#                             <th style="padding: 12px; border: 1px solid #ddd; text-align: left;">Action Details</th>
#                             <th style="padding: 12px; border: 1px solid #ddd; text-align: left;">Error Message</th>
#                         </tr>
#                     </thead>
#                     <tbody>
#                         {table_rows}
#                     </tbody>
#                 </table>
#             """

#             self.subject = f"Action Failures: {display_name} - {len(failed_actions)} Failed Actions"

#             self.body = f"""
#                 <p>Dear Team,</p>
                
#                 <p>The following <strong>{len(failed_actions)} {display_name}</strong> actions have failed during automated processing:</p>
                
#                 {table_html}
                
#                 <p><strong>Summary:</strong></p>
#                 <ul>
#                     <li>Action Type: {display_name}</li>
#                     <li>Total Failed Actions: {len(failed_actions)}</li>
#                     <li>Failed at: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}</li>
#                 </ul>
                
#                 <p>Please review the failed actions and take necessary corrective measures.</p>
                
#                 <p><em>This is an automated alert. Please do not reply.</em></p>
                
#                 <p><strong>Thank you!</strong><br>
#                 Automated Letter Action System</p>
#             """

#             self.authmail_and_send()
#             logger.info(f"Bulk failure email sent successfully for {action_type}")
#             return True

#         except Exception as e:
#             logger.error(f"Failed to send bulk failure email for {action_type}: {str(e)}")
#             logger.error(traceback.format_exc())
#             return False
