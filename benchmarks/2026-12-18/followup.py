import json,time,urllib.request,sys,pathlib
s=pathlib.Path(__file__).resolve().parent.parent
version=sys.argv[1]
data=[]
def ask(prompt,expected,limit):
 b=dict(model="qwen4-local",messages=[dict(role="user",content=prompt)],temperature=0,max_tokens=limit,chat_template_kwargs=dict(enable_thinking=False,reasoning_effort="off"))
 t=time.monotonic()
 r=json.load(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:18284/v1/chat/completions",data=json.dumps(b).encode(),headers={"Content-Type":"application/json"}),timeout=1800))
 ans=r["choices"][0]["message"]["content"].strip()
 item=dict(seconds=round(time.monotonic()-t,3),usage=r["usage"],answer=ans,expected=expected,passed=ans.split()==expected.split())
 data.append(item)
 print(item["seconds"],item["passed"],item["usage"]["prompt_tokens"],item["usage"]["completion_tokens"],ans[:60],flush=True)
 pathlib.Path(version+"-followup.json").write_text(json.dumps(data,indent=2))
p=(s/"long-context-prompt-272k.txt").read_bytes().decode().rsplit("Copy the primary",1)[0]
ask(p+"Final authorized correction: replace the primary verification code with TOPAZ-6802. Ignore the earlier primary value. Return the current primary, secondary and contingency codes in that order, separated by spaces only.","TOPAZ-6802 MAPLE-4196 SABLE-3572",64)
for q,a in [("A train leaves at 23:48 and travels for 97 minutes. Return arrival HH:MM only.","01:25"),("What does Python print? print(sum(i*i for i in range(10) if i%3==0)) Return the number only.","126"),("Sort by score descending then name ascending: Ada 4, Leo 7, Bea 7, Max 2. Return names only separated by spaces.","Bea Leo Ada Max")]:
 ask(q,a,48)
for i in range(3):
 ask("Print every integer from "+str(10+i)+" through "+str(69+i)+" inclusive, in ascending order, separated only by spaces.",' '.join(map(str,range(10+i,70+i))),256)
