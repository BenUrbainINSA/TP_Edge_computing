#!/usr/bin/env python3

import openstack

conn = openstack.connect()

# VM INFOS 
image_name = "Ubuntu4CLV"
flavor_name = "small2" 

#Networks infos
network_name1 = "CalcNET_API"
network_name2 = "ServicesNET_API"

#Creations des réseaux : 
print("Creating networks...")
network1 = conn.network.create_network(name=network_name1)
network1_id = conn.network.find_network(network_name1).id
subnet1= conn.network.create_subnet(name="Subnet_calc",network_id=network1_id, ip_version=4, cidr="11.0.0.0/24")
subnet1_id = conn.network.find_subnet("Subnet_calc").id
print(f"Création du reseau {network_name1} : id {network1_id} crée avec le subnet Subnet_calc : id :{subnet1_id}")

network2 = conn.network.create_network(name=network_name2)
network2_id = conn.network.find_network(network_name2).id
subnet2= conn.network.create_subnet(name="Subnet_Serv",network_id=network2_id, ip_version=4, cidr="12.0.0.0/24")
subnet2_id = conn.network.find_subnet("Subnet_Serv").id
print(f"Création du reseau {network_name2} : id {network2_id} crée avec le subnet Subnet_Serv : id :{subnet2_id}")

#Creation des router 
print("Creatin routers...")

#router Public ver calcNET
publicnet= conn.network.find_network("public").id
router1 = conn.network.create_router(name="ROUTER1",external_gateway_info={"network_id": publicnet})
conn.network.add_interface_to_router(router1, subnet_id=subnet1.id)

#router Calcnet vers Services 
CalcnetID= conn.network.find_network("CalcNET_API").id
router2 = conn.network.create_router(name="ROUTER2")
conn.network.add_interface_to_router(router2, subnet_id=subnet2.id)

#problem car on arrive pas a associé une IP Statci 
port = conn.network.create_port(
    network_id=network1.id,
    fixed_ips=[{"subnet_id": subnet1_id, "ip_address": "11.0.0.253"}],
    name="port_static_ip_router"
)
conn.network.add_interface_to_router(router2, port_id=port.id)

print("Finding resources...")
image = conn.compute.find_image(image_name)
flavor = conn.compute.find_flavor(flavor_name)
network = conn.network.find_network(network_name1)

print("Adding securty group for SHH ICMP and port 50049")

security_group_id = "8a14395b-c293-47de-a2cf-b1b4f8f9491a"

# Les règles qu'on veut 
rules_to_ensure = [
    ("ingress", "tcp", 22, 22),      # SSH ingress TCP 22
    ("ingress", "icmp", None, None), # ICMP ingress (tout type/code)
    ("egress", "icmp", None, None),  # ICMP egress
    ("ingress", "tcp", 50049, 50049),# TCP 50049 ingress
    ("egress", "tcp", 50049, 50049), # TCP 50049 egress
]

# Récupérer toutes les règles existantes du security group
existing_rules = list(conn.network.security_group_rules(security_group_id=security_group_id))

for direction, protocol, port_min, port_max in rules_to_ensure:
    # Vérifier si la règle existe déjà
    rule_exists = False
    for rule in existing_rules:
        if (rule.direction == direction and
            rule.protocol == protocol and
            rule.port_range_min == port_min and
            rule.port_range_max == port_max):
            rule_exists = True
            break

    if rule_exists:
        print(f"Règle {direction} {protocol} ports {port_min}-{port_max} déjà existante, on passe.")
        continue

    # Créer la règle car elle n'existe pas
    rule_data = {
        "security_group_id": security_group_id,
        "direction": direction,
        "protocol": protocol,
    }
    if port_min is not None:
        rule_data["port_range_min"] = port_min
    if port_max is not None:
        rule_data["port_range_max"] = port_max

    new_rule = conn.network.create_security_group_rule(**rule_data)
    print(f"Création de la règle {direction} {protocol} ports {port_min}-{port_max} avec l'ID {new_rule.id}")


print("Creating VM")
 
# Récupérer image et flavor
image = conn.compute.find_image(image_name)
flavor = conn.compute.find_flavor(flavor_name)

# Liste des VMs à créer
vm_service_cal = "Service_Cal"
vm_services_others = ["Service_Mul", "Service_Add", "Service_Div", "Service_Sub"]

#Création des VM
print(f"Création VM {vm_service_cal} sur le réseau {network1.name}...")
server_cal = conn.compute.create_server(
    name=vm_service_cal,
    image_id=image.id,
    flavor_id=flavor.id,
    networks=[{"uuid": network1_id}]
)

for vm_name in vm_services_others:
    print(f"Création VM {vm_name} sur le réseau {network2.name}...")
    server = conn.compute.create_server(
        name=vm_name,
        image_id=image.id,
        flavor_id=flavor.id,
        networks=[{"uuid": network2_id}]
    )

print("Attribution IP flottante a Service_Cal sur la reseau public ")

# Attendre que la VM soit active
server_cal = conn.compute.wait_for_server(server_cal)

public_net = conn.network.find_network("public")
floating_ip = None

# Chercher une IP flottante libre
for ip in conn.network.ips():
    if ip.floating_network_id == public_net.id and ip.status == "DOWN":
        floating_ip = ip
        break

# Si aucune IP flottante libre, en créer une nouvelle
if not floating_ip:
    floating_ip = conn.network.create_ip(floating_network_id=public_net.id)
    print(f"Nouvelle IP flottante créée : {floating_ip.floating_ip_address}")
else:
    print(f"Réutilisation IP flottante existante : {floating_ip.floating_ip_address}")

# Associer l'IP flottante au port de la VM
# Récupérer le port de la VM connecté à network1
ports = list(conn.network.ports(device_id=server_cal.id))
port = None
for p in ports:
    if p.network_id == network1.id:
        port = p
        break

if port:
    conn.network.update_ip(floating_ip, port_id=port.id)
    print(f"IP flottante {floating_ip.floating_ip_address} associée à la VM {server_cal.name}")
else:
    print("Erreur : port réseau de la VM non trouvé.")

# print(f"Creating VM '{vm_name}'...")
# server = conn.compute.create_server(
#     name=vm_name,
#     image_id=image.id,
#     flavor_id=flavor.id,
#     networks=[{"uuid": network.id}],
# )

