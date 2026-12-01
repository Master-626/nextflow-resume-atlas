# Only for the controlled 25.10.2 workflow in this folder.
# Independent Python JSON verification: verify.py.
BEGIN { FS="\t"; print "task_id\tdump_name" }
FNR==NR {
    if(FNR>1) {
        k=$4 SUBSEP $5
        if(k in trace) exit 3
        trace[k]=$1
    }
    next
}
/^\[[^]]+\] cache hash: .*; mode: [A-Z]+; entries: \[$/ {
    original=$0
    i=0; body=""; p=""; tag=""; inblock=1; next
}
inblock {
    body=body $0 "\n"
    if ($0 ~ /^        "value": "/) {
        value=$0; sub(/^        "value": "/,"",value); sub(/"$/,"",value)
        if(i==1) p=value
        if(i==3 && value!="label") exit 3
        if(i==4) tag=value
        if(i==5 && !((p=="SORT_WORDS" && value=="words") || (p=="COUNT_LINES" && value=="sorted"))) exit 3
        i++
    }
    if($0=="]") {
        k=p SUBSEP tag
        if(!(k in trace) || seen[k]++ || i<7 || index(original,"[" p " (")!=1) exit 3
        display=substr(original,2,index(original,"]")-2); if(display in headers) exit 3; headers[display]=1
        print trace[k] "\t" display
        n++; inblock=0
    }
    next
}
{ exit 3 }
END { if (inblock || n!=4) exit 3 }
