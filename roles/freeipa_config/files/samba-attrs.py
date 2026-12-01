#!/usr/bin/python3
"""Give FreeIPA users the Samba attributes an LDAP-backed SMB server reads.

sambaSID is the domain SID plus the user's RID (range base RID + offset in the ID range);
sambaNTPassword is seeded from the MD4 of the UTF-16LE password given as JSON {user: password} on stdin (never printed);
FreeIPA then refreshes it at every password change. A user without a given password gets no hash until its next change.
--noexpire=A,B marks those users' passwords as never expiring (flag X).
Usage: samba-attrs.py [--check|--selftest] [--noexpire=A,B] USER...; prints "changed", "would change" or "ok" per user.
"""
import binascii
import glob
import json
import subprocess
import sys
import time
import urllib.parse

import ldap
import ldap.filter
import ldap.sasl

FLAGS = b"[U          ]"
FLAGS_NOEXPIRE = b"[UX         ]"


def nt_hash(password):
    out = subprocess.run(["openssl", "dgst", "-md4", "-provider", "legacy", "-provider", "default", "-r"],
                         input=password.encode("utf-16-le"), capture_output=True, check=True).stdout
    return out.split()[0].upper()


def main():
    args = sys.argv[1:]
    if "--selftest" in args:
        sys.exit(0 if nt_hash("password") == b"8846F7EAEE8FB117AD06BDD830B7586C" else "NT hash self-test failed")
    check = "--check" in args
    noexpire = [n for a in args if a.startswith("--noexpire=") for n in a.split("=", 1)[1].split(",") if n]
    users = [a for a in args if not a.startswith("--")]
    passwords = json.load(sys.stdin)
    base = None
    with open("/etc/ipa/default.conf", encoding="utf-8") as conf:
        for line in conf:
            if line.startswith("basedn"):
                base = line.split("=", 1)[1].strip()
    sockets = glob.glob("/run/slapd-*.socket")
    if base is None or len(sockets) != 1:
        sys.exit("cannot find the base DN or the directory socket")
    conn = ldap.initialize("ldapi://" + urllib.parse.quote(sockets[0], safe=""))
    conn.sasl_interactive_bind_s("", ldap.sasl.external())

    domain = conn.search_s("cn=ad,cn=etc," + base, ldap.SCOPE_SUBTREE,
                           "(ipaNTSecurityIdentifier=*)", ["ipaNTSecurityIdentifier"])
    if len(domain) != 1:
        sys.exit("expected one domain SID entry, found %d" % len(domain))
    domain_sid = domain[0][1]["ipaNTSecurityIdentifier"][0].decode()
    ranges = [(int(e["ipaBaseID"][0]), int(e["ipaIDRangeSize"][0]), int(e["ipaBaseRID"][0]))
              for _, e in conn.search_s("cn=ranges,cn=etc," + base, ldap.SCOPE_ONELEVEL,
                                        "(&(objectClass=ipaIDrange)(ipaBaseRID=*))",
                                        ["ipaBaseID", "ipaIDRangeSize", "ipaBaseRID"])]

    for name in users:
        found = conn.search_s("cn=users,cn=accounts," + base, ldap.SCOPE_ONELEVEL,
                              "(uid=%s)" % ldap.filter.escape_filter_chars(name),
                              ["uidNumber", "objectClass", "sambaSID", "sambaNTPassword", "sambaAcctFlags", "sambaPwdLastSet"])
        if len(found) != 1:
            # A preview runs before the account exists: report it instead of failing.
            if check and not found:
                print("would change " + name + " (account not created yet)")
                continue
            sys.exit("user %s not found" % name)
        dn, attrs = found[0]
        uid = int(attrs["uidNumber"][0])
        rid = [b_rid + uid - b_id for b_id, size, b_rid in ranges if b_id <= uid < b_id + size]
        if len(rid) != 1:
            sys.exit("user %s has no single RID" % name)
        wanted = {
            "sambaSID": ("%s-%d" % (domain_sid, rid[0])).encode(),
            "sambaAcctFlags": FLAGS_NOEXPIRE if name in noexpire else FLAGS,
        }
        if passwords.get(name):
            wanted["sambaNTPassword"] = nt_hash(passwords[name])
        mods = []
        if b"sambaSamAccount" not in attrs["objectClass"]:
            mods.append((ldap.MOD_ADD, "objectClass", [b"sambaSamAccount"]))
        for attr, value in wanted.items():
            if attrs.get(attr) != [value]:
                mods.append((ldap.MOD_REPLACE, attr, [value]))
        # Samba reads a missing sambaPwdLastSet as "password must be changed" and refuses the login; set once, never refreshed.
        if "sambaPwdLastSet" not in attrs:
            mods.append((ldap.MOD_ADD, "sambaPwdLastSet", [str(int(time.time())).encode()]))
        if mods and not check:
            conn.modify_s(dn, mods)
        pending = " (hash comes with the next password change)" if "sambaNTPassword" not in wanted and "sambaNTPassword" not in attrs else ""
        print(("would change " if check and mods else "changed " if mods else "ok ") + name + pending)


if __name__ == "__main__":
    main()
