from pathlib import Path
import json, time
from playwright.sync_api import sync_playwright, expect
from reportlab.pdfgen import canvas
ROOT=Path(__file__).parent
OUT=ROOT/'screens'
OUT.mkdir(exist_ok=True)
invoice=ROOT/'synthetic-invoice.pdf'
c=canvas.Canvas(str(invoice),pagesize=(612,792))
for i,line in enumerate(['INVOICE','Vendor: Tulip Office Supplies','Invoice number: INV-DEMO-007','Date: 2026-12-01','Currency: EUR','Net: 100.00','VAT: 21.00','Total: 120.00','Description: Office stationery']):
 c.setFont('Helvetica-Bold' if i==0 else 'Helvetica',17 if i==0 else 13);c.drawString(72,720-i*30,line)
c.save()
scenes=[]
def shot(chapter,title,cap,voice,focus=None):
 p.wait_for_timeout(220)
 if focus:
  loc=focus if not isinstance(focus,str) else p.get_by_text(focus,exact=True).first
  loc.scroll_into_view_if_needed()
  p.wait_for_timeout(220)
  box=loc.bounding_box()
  if box: box={k:round(v) for k,v in box.items()}
 else: box=None
 file=f'{len(scenes)+1:02d}.png'
 p.screenshot(path=str(OUT/file),animations='disabled')
 scenes.append(dict(chapter=chapter,title=title,caption=cap,voice=voice,screen=file,focus=box))
 (ROOT/'scenes.json').write_text(json.dumps(scenes,indent=2))
 print(file,title,flush=True)
def nav(n):
 p.get_by_role('button',name=n,exact=True).click()
 p.evaluate('window.scrollTo(0,0)')
 p.wait_for_timeout(180)
def fill(label,val,exact=True):
 p.get_by_label(label,exact=exact).fill(val)
def click(name):p.get_by_role('button',name=name,exact=True).click()
with sync_playwright() as pw:
 browser=pw.chromium.launch(headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
 p=browser.new_page(viewport={'width':1440,'height':900},device_scale_factor=1)
 p.goto('http://127.0.0.1:8765/',wait_until='networkidle')
 expect(p.get_by_text('Browser mode ready')).to_be_visible()
 shot('INTRO','One workbench, seven projects','Open the GitHub Pages link; choose any project in the sidebar.',
      'Welcome to the F D E engineering workbench. This is the actual deployed application build. Seven projects are available from one interface, with a no-install browser mode and a complete Docker-based backend.')
 fill('Requirement','Validate invoice arithmetic');fill('Acceptance criteria','Net plus VAT must equal the invoice total.')
 shot('01 DISCOVERY','Define a measurable requirement','Capture the business need, stakeholder, acceptance criteria, and priority.',
      'First, customer discovery. A finance lead needs to validate invoice totals. We record a must-have requirement with a measurable acceptance criterion, then add it to the backlog.',p.get_by_role('button',name='Add requirement'))
 click('Add requirement');expect(p.get_by_text('Validate invoice arithmetic')).to_be_visible()
 p.get_by_label('Status for Validate invoice arithmetic').select_option('accepted')
 fill('Question','What causes invoice delays?');fill('Finding / observation','Manual arithmetic checks create unnecessary rework.')
 click('Record interview')
 expect(p.get_by_text('Manual arithmetic checks create unnecessary rework.')).to_be_visible()
 shot('01 DISCOVERY','Capture stakeholder evidence','Requirement accepted; stakeholder interview saved.',
      'The backlog is persisted, and the requirement moves to accepted. We also record a fictional stakeholder interview. Acceptance criteria keep the implementation connected to the business problem.',p.get_by_text('Validate invoice arithmetic',exact=True))
 fill('actual','12')
 click('Add KPI');expect(p.get_by_text('12 minutes')).to_be_visible()
 shot('01 DISCOVERY','Track an outcome','Illustrative KPI: 20-minute baseline, 12-minute target, 12-minute sample actual.',
      'Next, the success metric. In this fictional example, review time moves from twenty minutes to twelve. The workspace can be exported as JSON. These are demo values, not measured customer results.',p.get_by_role('table'))
 nav('02 Review')
 shot('02 DOCUMENT REVIEW','Upload a document','Use PDF, image or text input. This sample PDF deliberately has the wrong total.',
      'Project two is intelligent document review. The application supports pasted text, PDF extraction, and image O C R. We upload a synthetic invoice PDF with an incorrect total.',p.get_by_label('Upload document'))
 p.get_by_label('Upload document').set_input_files(str(invoice))
 expect(p.get_by_text('Net + VAT does not equal total')).to_be_visible(timeout=15000)
 shot('02 DOCUMENT REVIEW','Detect a validation exception','100 + 21 does not equal 120. Approval is blocked.',
      'The uploaded PDF was actually parsed. The supplier, date, currency, amounts, and description are extracted. The rules detect that one hundred plus twenty-one is not one hundred twenty, so approval is blocked.',p.get_by_text('Net + VAT does not equal total',exact=True))
 fill('total','121.00');fill('Decision or correction reason','Corrected total using the original amounts.')
 click('Save corrections');expect(p.get_by_text('All configured validation checks pass.')).to_be_visible()
 shot('02 DOCUMENT REVIEW','Correct and revalidate','Change total to EUR 121.00. Validation now passes.',
      'A human reviewer corrects the total to one hundred twenty-one euros and records the reason. The validation checks run again. Approval is now available once a decision reason is supplied.',p.get_by_text('All configured validation checks pass.'))
 fill('Decision or correction reason','Verified the corrected invoice.')
 click('approved');expect(p.get_by_text('Verified the corrected invoice.')).to_be_visible()
 shot('02 DOCUMENT REVIEW','Approve with an audit trail','The corrected invoice is approved; both actions are retained.',
      'The reviewer approves the invoice. The audit history records the correction and approval. No real payment is made. In Docker mode, Fast A P I and SQLite persist the review records.',p.get_by_text('Verified the corrected invoice.'))
 nav('03 Integration')
 fill('Email','demo@example.test');fill('Password (12+ characters)','Demo-only-password!2026')
 shot('03 API INTEGRATION','Create a local demo account','Fictional account; do not use a real password.',
      'Project three demonstrates protected A P I operations. We register a fictional user. The browser version uses device-local account records. Docker mode uses Fast A P I, PostgreSQL, and J W T based authentication.',p.get_by_role('button',name='Register & sign in'))
 click('Register & sign in');expect(p.get_by_text('Signed in as demo@example.test')).to_be_visible()
 fill('Title','Invoice review integration');fill('Content','Validated invoice can now be sent to the finance team.')
 click('Publish post');expect(p.get_by_text('Invoice review integration')).to_be_visible()
 shot('03 API INTEGRATION','Publish a protected record','A signed-in account creates a post.',
      'After signing in, we publish a post. This is a simple integration example with authenticated create, read, update, and delete operations.',p.get_by_text('Invoice review integration',exact=True))
 click('Vote');expect(p.get_by_text('1 votes',exact=False)).to_be_visible()
 click('Edit');fill('Title','Invoice review integration — verified');click('Save changes')
 expect(p.get_by_text('Invoice review integration — verified')).to_be_visible()
 shot('03 API INTEGRATION','Update the record and vote','Owner edits the post and the vote is persisted.',
      'Voting and editing work, and the record retains its owner. The browser data stays on this device; the local backend has actual server authorization and a PostgreSQL database.',p.get_by_text('Invoice review integration — verified',exact=True))
 nav('04 Knowledge')
 click('Load permitted documents');expect(p.get_by_text('Expense submissions',exact=True)).to_be_visible()
 shot('04 ENTERPRISE RAG','Load employee-visible policies','The default employee key filters the document library.',
      'Project four is an enterprise knowledge assistant. First, we load policies as an employee. Only authorized documents are available for semantic retrieval. The default question is about expense receipts.',p.get_by_text('Expense submissions',exact=True))
 fill('Knowledge access token','local-finance-demo');click('Load permitted documents');expect(p.get_by_text('Finance invoice policy',exact=True)).to_be_visible()
 shot('04 ENTERPRISE RAG','Change the access role','Finance access includes the finance-only invoice policy.',
      'Switching to the fictional finance demo key exposes an additional finance policy. In browser mode these keys are illustrative, not a real security boundary. Docker mode enforces the role filter before retrieval.',p.get_by_text('Finance invoice policy',exact=True))
 nav('05 Agents')
 click('Run workflow');expect(p.get_by_text('Alfama walk')).to_be_visible()
 shot('05 AGENTIC AI','Run the TripMate workflow','Three-day Lisbon itinerary; workflow pauses for human review.',
      'Project five is TripMate. We request three days in Lisbon. The browser version creates a plan from a local catalog. The Docker implementation uses an Ollama model to route the request in LangGraph, with persistent checkpoints.',p.get_by_text('awaiting approval',exact=True))
 thread=p.get_by_label('Existing thread ID').input_value()
 nav('01 Discovery');nav('05 Agents');fill('Existing thread ID',thread);click('Resume saved thread')
 expect(p.get_by_text('awaiting approval',exact=True)).to_be_visible()
 shot('05 AGENTIC AI','Resume a saved checkpoint','Return to the saved thread without recreating the trip.',
      'We leave the module and resume the saved thread. Its pending state remains intact. This demonstrates how a long-running workflow can pause, persist its state, and resume later.',p.get_by_role('button',name='Resume saved thread'))
 click('Approve itinerary');expect(p.get_by_text('Approved itinerary; no bookings made').last).to_be_visible()
 shot('05 AGENTIC AI','Human approval','Itinerary approved; no bookings or payments are made.',
      'The human approves the plan, and the workflow completes. The approval is explicit; this project does not make real travel bookings or initiate payments.',p.get_by_text('Approved itinerary; no bookings made').last)
 nav('06 Evaluations')
 click('Run evaluation');expect(p.get_by_text('100%',exact=True).first).to_be_visible()
 shot('06 AI EVALUATIONS','Run the reference experiment','Five reference cases score 100% on these deterministic checks.',
      'Project six tests A I output quality. The reference changelog generator is deterministic and passes the five-case dataset. We score accuracy, completeness, and formatting separately. A reference score is not a claim about language-model accuracy.',p.locator('.metrics'))
 p.get_by_label('Task mode').select_option('regression');click('Run evaluation');expect(p.get_by_text('Experiment regression')).to_be_visible()
 shot('06 AI EVALUATIONS','Catch a deliberate regression','Bad output lowers the scores and triggers a failed experiment.',
      'Now we run regression mode, which deliberately inserts a bad output. The experiment fails. This is useful for detecting quality regressions before promoting a new model or prompt.',p.get_by_text('Experiment regression'))
 p.get_by_label('Human rating').select_option('fail');fill('Reason','Fabricated change is not in the source commits.');click('Save feedback')
 expect(p.get_by_text('Fabricated change is not in the source commits.')).to_be_visible()
 shot('06 AI EVALUATIONS','Record human feedback','Persist the reviewer rating and rationale alongside the experiment.',
      'We add a human fail rating and explain why. The feedback and experiment history are stored. The L L M mode also supports on-device generation, or Ollama in the Docker version.',p.get_by_text('Fabricated change is not in the source commits.'))
 nav('07 Deployment')
 fill('New task','Verify seven-project deployment');click('Add task')
 expect(p.get_by_text('Verify seven-project deployment')).to_be_visible()
 shot('07 PRODUCTION','Create a persistent task','Create a task using the full-stack project interface.',
      'Finally, the production deployment module. We create a task. This interface is the React front end for the task board, which uses a Go A P I and Mongo D B in the full-stack version.',p.get_by_text('Verify seven-project deployment'))
 click('Complete');expect(p.get_by_role('button',name='Completed',exact=True)).to_be_disabled()
 p.reload(wait_until='networkidle');nav('07 Deployment');expect(p.get_by_text('Verify seven-project deployment')).to_be_visible();expect(p.get_by_role('button',name='Completed',exact=True)).to_be_disabled()
 shot('07 PRODUCTION','Verify persistence after reload','Completed task survives a page reload.',
      'Complete the task and reload the page. The task and its completed state remain. In browser mode this is local storage; in Docker it is the Mongo D B service. The topology is React, Nginx, Go, and Mongo D B.',p.get_by_role('button',name='Completed',exact=True))
 browser.close()
(ROOT/'scenes.json').write_text(json.dumps(scenes,indent=2))
print('Captured',len(scenes),'scenes',flush=True)
