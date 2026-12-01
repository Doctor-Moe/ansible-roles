# Ansible roles

[![lint](https://github.com/Doctor-Moe/ansible-roles/actions/workflows/lint.yml/badge.svg)](https://github.com/Doctor-Moe/ansible-roles/actions/workflows/lint.yml)

Idempotent Ansible roles that reconcile appliances and services through their REST APIs: an OPNsense firewall pair, identity and storage products, and CI tooling. Each role is self-contained, documents its variables and an example in its README, and honours check mode.

## Roles

| Role | What it does |
| --- | --- |
| [`opnsense_api`](roles/opnsense_api) | Task files that read and write the objects of an OPNsense firewall through its REST API, for roles that declare them (VLANs, virtual addresses, gateways, NAT and filter rules, Unbound overrides, DHCP reservations...). |
| [`opnsense_firewall`](roles/opnsense_firewall) | Reads, and manages declared aliases of, an OPNsense firewall through its REST API. |
| [`opnsense_haproxy`](roles/opnsense_haproxy) | Declares load-balanced TCP services (a virtual address and a port, members, a health check) as objects of the HAProxy plugin of an OPNsense firewall through its REST API. |
| [`opnsense_interfaces`](roles/opnsense_interfaces) | Declares the VLAN devices, the assigned interfaces with their addresses and the virtual addresses (CARP, IP aliases, proxy ARP) of an OPNsense firewall through its REST API. |
| [`opnsense_kea`](roles/opnsense_kea) | Reads, and manages the declared DHCPv4 subnets of, the Kea service of an OPNsense firewall through its REST API. |
| [`opnsense_monit`](roles/opnsense_monit) | Declares the settings, the mail alert, the tests and the monitored services of the Monit plugin of an OPNsense firewall through its REST API. |
| [`opnsense_nat`](roles/opnsense_nat) | Declares the outbound NAT, the IPv6 prefix translation (NPTv6) and the port forwards of an OPNsense firewall through its REST API. |
| [`opnsense_openvpn`](roles/opnsense_openvpn) | Declares OpenVPN client instances of an OPNsense firewall, with the certificate authorities and the static keys they use, through its REST API. |
| [`opnsense_routing`](roles/opnsense_routing) | Declares the gateways of an OPNsense firewall, their monitoring, the default gateway of each IP family and its static routes, through its REST API. |
| [`opnsense_syslog`](roles/opnsense_syslog) | Declares the remote syslog destinations of an OPNsense firewall through its REST API. |
| [`opnsense_tailscale`](roles/opnsense_tailscale) | Declares the settings and the advertised routes of the Tailscale plugin of an OPNsense firewall through its REST API. |
| [`opnsense_unbound`](roles/opnsense_unbound) | Declares the settings, the access lists, the host overrides, the DNS block lists and the query forwarding of the Unbound resolver of an OPNsense firewall through its REST API. |
| [`rest_endpoint`](roles/rest_endpoint) | Works out how the control node reaches the REST API of a pfSense or an OPNsense firewall, and publishes the result as facts of localhost. |
| [`ascender_config`](roles/ascender_config) | Brings a running Ascender (or AWX) controller in line with a declared list of projects, through its REST API. |
| [`semaphore_config`](roles/semaphore_config) | Declares [Semaphore UI](https://github.com/semaphoreui/semaphore) projects in Ansible variables and brings a running Semaphore in line with them, through its API |
| [`warpgate_config`](roles/warpgate_config) | Manages the roles, SSH targets and users of a Warpgate bastion host through its admin API, from declared variables. |
| [`portainer_config`](roles/portainer_config) | Configures a running Portainer (Business or Enterprise edition) through its API |
| [`keycloak_config`](roles/keycloak_config) | Declares the content of a Keycloak realm in Ansible variables and brings a running Keycloak in line with it |
| [`freeipa_config`](roles/freeipa_config) | Declares the content of a FreeIPA directory in Ansible variables and brings a running FreeIPA server in line with it |
| [`truenas_storage`](roles/truenas_storage) | Prepares a TrueNAS SCALE server to serve Proxmox VE disks over iSCSI, for the storage plugin installed by the pvetruenasplugin role. |
| [`truenas_ipa`](roles/truenas_ipa) | Sets the directory service of a TrueNAS server through the TrueNAS API (directoryservices.update), for identities only, in one of two ways |
| [`truenas_certificate`](roles/truenas_certificate) | Installs a certificate from FreeIPA as the web UI certificate of a TrueNAS SCALE server. |
| [`ca_trust`](roles/ca_trust) | Adds certificate authorities to the system trust store, for a host that cannot or should not be enrolled in the directory that issues them (a hypervisor, an appliance, a build machine). |
| [`pve_qdevice`](roles/pve_qdevice) | Gives a two-node Proxmox VE cluster a third vote |
| [`pve_truenas_plugin`](roles/pve_truenas_plugin) | Installs the TrueNAS storage plugin (truenas-proxmox-plugin) on Proxmox VE hosts from its signed package repository, and declares the TrueNAS storages (iSCSI or NVMe/TCP zvols driven through the TrueNAS API) in the PVE storage configuration. |
| [`pve_firewall`](roles/pve_firewall) | Manages the firewall rules and options of one Proxmox VE guest (LXC container or QEMU VM), of one PVE node or of the cluster, through pvesh run on a node of the cluster. |

The `opnsense_*` roles depend on `opnsense_api`, which depends on `rest_endpoint`; the others stand alone.

## Use

Copy or vendor the roles you need into a `roles/` directory, or point `roles_path` at this checkout. Every role lists its requirements and supported platforms in its README.

## License

MIT. See `LICENSE`.
