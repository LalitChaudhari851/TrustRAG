"""Fictional service records. Each expected fact is grounded in the source indicated."""
from pathlib import Path
import hashlib, json, sys
here=Path(__file__).resolve().parent
def make(lab):
    records = [
        ("Mirage","search indexing","Pine Bell","pool","Timber","shards","shard count","document ID"),
        ("Rivet","stream processing","Jet-47","cluster","Valley","partitions","partition count","sequence ID"),
        ("Finch","account import","Basin","pipeline","Cliff","workers","worker count","profile ID"),
        ("Haven","image conversion","Poppy Gate","relay","Prairie","slots","slot count","asset ID"),
    ] if lab else [
        ("Praxis","voucher issuance","Sorbet","broker","Linden","lanes","lane limit","voucher hash"),
        ("Fjord","archive restoration","NX-45","vault","Quartz","sessions","session limit","volume serial"),
        ("Lattice","configuration rollout","Skylark Cove","channel","Sequoia","targets","target limit","deployment nonce"),
        ("Silo","inventory streaming","Ridgeway","topic","Glacier","replicas","replica limit","offset pair"),
        ("Zephyr","certificate renewal","VT-814","gateway","Cobalt","connections","connection limit","issuer code"),
        ("Granite","build scheduling","Rose Water","pool","Hearth","containers","container limit","job signature"),
        ("Cosmos","payment reconciliation","Chimes","ledger","Vesper","writers","writer limit","batch reference"),
        ("Dune","metrics collection","Copper Rail","collector","Iceberg","streams","stream limit","sensor UUID")]
    docs={}
    cases=[]
    def ask(kind,q,gold,*facts):
        for fact in facts:
            assert any(fact in docs[g] for g in gold), (q,fact)
        cases.append(dict(id=("l" if lab else "t")+str(len(cases)+1).zfill(2),type=kind,query=q,gold=gold,facts=facts))
    for i,(service,job,link,noun,team,units,limit,key) in enumerate(records):
        main=service.lower()+(".md" if i%2 else ".txt")
        directory="registry-"+str(137+19*i)+[".html",".pdf",".pptx",".docx"][i%4]
        cap=f"{[27,42,15,68,19,24,35,52][i]} {units}"
        hold=f"{[42,88,76,21,13,47,58,61][i]} hours"
        sla=f"{[14,31,26,18,37,16,24,49][i]} minutes"
        flag=f"opsview {service.lower()} check --scope region-{i+2} --details"
        label=link+" "+noun
        sections=[f"Approved {service} {job} settings, revision R{8+i}. The current {limit} is {cap}."]
        for j,topic in enumerate(["Planning","Change control","Validation","Routing","Metrics","Continuity","Inspection","Scheduling","Alerting","Audit","Retention"]):
            sections.append(f"## {service} {topic}\n"+
                ["Changes require two maintainers and a ticket. The reviewer checks capacity across the region. Include incident records in the final review.",
                "Do not run a new operation during maintenance. Use the region dashboard to track active work. Stop requests when a replica loses quorum.",
                "Retain the original identifier during recovery. Compare the last two checkpoints before enabling writes. Document any exceptions in the tenant log.",
                "Production and staging use separate credentials. Confirm the region before inspection. Attach the read-only report to the record and close the change."][(j+i)%4])
            if j==2: sections.append(f"For {service} {job}, the consistency field is the {key}.")
            if j==3: sections.append([
                f"Every {service} {job} request passes through the {label}.",
                f"The {label} receives all {job} traffic for {service}.",
                f"{service} uses the {label} for {job}.",
                f"Production dependency for {service} {job}: {label}."][i%4])
            if j==6: sections.append(f"To inspect {service} regional health run `{flag}`.")
            if j==10: sections.append(f"Keep successful {service} {job} reports for {hold} before deletion.")
        docs[main]="\n\n".join(sections)
        docs["old-"+service.lower()+".html"]=f"Obsolete revision of {service} {job}. The {limit} was 95 {units}. Reports expired after 90 hours. Retired settings."
        docs[directory]=[
            f"The {label} is operated by team {team}. Allow {sla} to acknowledge a fault.",
            f"Production registry: {label}. Support owner: {team}. Incident acknowledgement target: {sla}.",
            f"Team {team} maintains the {label} and acknowledges incidents within {sla}.",
            f"{label} operations are assigned to {team}. The acknowledgement deadline is {sla}."][i%4]
        ask("revision",f"What is the approved {limit} for {service} {job} today?",[main],cap)
        ask("sections",f"Name the consistency field for {service} {job} and specify how long successful reports are kept.",[main],key,hold)
        ask("indirect",[
            f"Who operates the infrastructure used for {service} {job} and how quickly must they acknowledge faults?",
            f"For the {noun} behind {service} {job}, which group supports it and what is the incident acknowledgement target?",
            f"Identify the maintainers of the {noun} used by {service} for {job} and give their acknowledgement deadline.",
            f"Which team is responsible for the production dependency of {service} {job}, and when must it acknowledge an incident?"][i%4],[main,directory],team,sla)
        ask("command",f"Return only the command to inspect {service} regional health.",[main],flag)
        ask("routing",f"What {noun} does {service} rely on for {job}?",[main],link)
        ask("negative",f"What is the annual license fee for {service} {job}?",[])
        ask("semantic",f"When can I delete a successful {service} report?",[main],hold)
        if i%2:
            ask("compare",f"Give both approved limits for {prev_s} {prev_job} and {service} {job}, with units.",[prev_main,main],prev_cap,cap)
        prev_s,prev_job,prev_main,prev_cap=service,job,main,cap
    if not lab:
        docs.update({"exceptions.txt":"The Inlet audit mirror runs in Dublin. Its active retention exemption is recorded on docket GX-902. The Dune staging collector is isolated from this mirror.",
            "billing.html":"Exception GX-902 is authorized by Laurel. Review every 72 days. Exception GX-901 is handled by Bluebird.",
            "deploy.md":"Before activating Wren read replicas, install the Maple Pie adapter. Then set read_ttl=171. Do not change primary timeouts.",
            "adapter.docx":"Maple Pie adapter compatibility table. Minimum supported runtime version is 6.23. Older runtimes need a separate build.",
            "store.txt":"The production Orbial event store forwards recovery snapshots to bucket shadow-29. Test environments use shadow-18.",
            "locations.pdf":"Bucket shadow-29 resides in Oslo. Bucket shadow-18 resides in Vienna. The registry is maintained in Tokyo."})
        ask("indirect","Who authorized the retention exemption for the Inlet audit mirror and how often is it reviewed?",["exceptions.txt","billing.html"],"Laurel","72 days")
        ask("indirect","Which adapter is required for Wren read replicas and what minimum runtime does it need?",["deploy.md","adapter.docx"],"Maple Pie","6.23")
        ask("indirect","Which city stores the recovery snapshots for the production Orbial event store?",["store.txt","locations.pdf"],"Oslo")
        ask("negative","What authentication protocol is required by the Inlet mirror?",[])
    return dict(docs=docs,cases=cases,live_ids=[c["id"] for c in cases])
if __name__=="__main__":
    for name in ("lab","atlas"):
        data=make(name=="lab")
        print(name,len(data["cases"]))
        with (here/(name+".json")).open("x",encoding="utf8") as fp: json.dump(data,fp,indent=2)
    names=["lab.json","atlas.json","protocol.md","fixtures.py"]
    with (here/"frozen.json").open("x") as fp:
        json.dump({k:hashlib.sha256((here/k).read_bytes().replace(b"\r\n",b"\n")).hexdigest() for k in names},fp,indent=2)
