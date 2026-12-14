"""Create fresh Stellar TESTNET demo accounts via friendbot and exercise them.

Requires: pip install stellar-sdk   (only this script; the pulse tool itself
is zero-dependency). Testnet XLM is free and worthless -- never reuse these
keys on mainnet. Secrets are written to ./testnet-secrets.json (gitignored).
"""
import json, os, urllib.request
from stellar_sdk import Keypair, Server, TransactionBuilder, Network, Asset, Memo

HORIZON="https://horizon-testnet.stellar.org"
server=Server(HORIZON)
main=Keypair.random(); counter=Keypair.random()
evidence={"network":"testnet","horizon":HORIZON,"accounts":{},"transactions":[]}

def friendbot(kp,label):
    url=f"https://friendbot.stellar.org/?addr={kp.public_key}"
    req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0 stellar-wallet-pulse"}); 
    with urllib.request.urlopen(req,timeout=60) as r:
        data=json.load(r)
    h=data.get("hash") or data.get("id")
    evidence["accounts"][label]={"public_key":kp.public_key}
    evidence["transactions"].append({"label":f"friendbot fund {label}","hash":h})
    print(label,kp.public_key,"fund tx",h)

friendbot(main,"demo"); friendbot(counter,"counterparty_issuer")

def submit(source_kp, build_fn, label):
    acct=server.load_account(source_kp.public_key)
    tx=build_fn(TransactionBuilder(acct,Network.TESTNET_NETWORK_PASSPHRASE,base_fee=100)).set_timeout(60).build()
    tx.sign(source_kp)
    resp=server.submit_transaction(tx)
    evidence["transactions"].append({"label":label,"hash":resp["hash"],"ledger":resp.get("ledger")})
    print(label,resp["hash"])
    return resp

submit(main, lambda b: b.append_payment_op(counter.public_key,Asset.native(),"25").add_text_memo("stellar-wallet-pulse demo"), "payment 25 XLM demo->counterparty")
pulse=Asset("PULSE",counter.public_key)
submit(main, lambda b: b.append_change_trust_op(pulse), "change trustline PULSE")
submit(counter, lambda b: b.append_payment_op(main.public_key,pulse,"100").add_text_memo("PULSE demo asset"), "payment 100 PULSE counterparty->demo")
submit(main, lambda b: b.append_manage_data_op("pulse.agent","stellar-wallet-pulse"), "manage_data pulse.agent")
submit(main, lambda b: b.append_set_options_op(home_domain="example.org"), "set home_domain")
submit(main, lambda b: b.append_payment_op(counter.public_key,Asset.native(),"1.5"), "payment 1.5 XLM demo->counterparty")

secret_path="testnet-secrets.json"  # gitignored; never commit
with open(secret_path,"w") as f:
    json.dump({"demo_secret":main.secret,"demo_public":main.public_key,
               "counterparty_secret":counter.secret,"counterparty_public":counter.public_key},f,indent=2)
os.chmod(secret_path,0o600)
ev_path="testnet-evidence.json"
with open(ev_path,"w") as f: json.dump(evidence,f,indent=2)
print(json.dumps(evidence,indent=2))
