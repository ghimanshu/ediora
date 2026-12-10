Deployment sequence for gbless.in
1. Deploy the application
    Deploy the new application on the VPS and confirm that its container is running.

    Expected container:
    gbless-academy-journal

    Confirm the container:
    docker ps

    Confirm the VPS port mapping:
    docker port gbless-academy-journal

    The application must be reachable on VPS port 8081.

    Test it locally on the VPS:
    curl -I http://127.0.0.1:8081

    A successful response confirms that the application itself is running.

2. Check the VPS firewall
    Port 8081 was not initially allowed by the VPS firewall. The firewall already allowed ports 22, 80 and 443.

    Add an inbound rule with:
    Action:   Accept
    Protocol: TCP
    Port:     8081
    Source:   Any
    Apply or synchronize the firewall rules to the VPS.

    After applying the rule, the application can be tested externally at:
    http://200.97.179.5:8081

3. Point the domain to the VPS
    Update the DNS A record for the root domain:
    Type:   A
    Name:   @
    Value:  200.97.179.5
    TTL:    300

    This replaced the previous destination:
    2.57.91.91

    The email records were left unchanged.

    Check DNS propagation from Windows:
    nslookup gbless.in

    Expected result:
    Name:    gbless.in
    Address: 200.97.179.5

    You can also check from the VPS:
    dig +short gbless.in

    DNS is ready when the result is consistently:
    200.97.179.5

4. Locate the Caddy configuration
    Caddy is running in this container:
    edora-frontend-caddy-1

    Find the host-side file mounted as /etc/caddy/Caddyfile:
    docker inspect edora-frontend-caddy-1 --format '{{range .Mounts}}{{println .Source "->" .Destination}}{{end}}'

    Find the output line that ends with: /etc/caddy/Caddyfile
    The path on the left is the file to edit.

    Do not edit only the file inside the running container, because that change may be lost when the container is recreated.

5. Back up the Caddyfile
    Replace /path/to/Caddyfile with the actual host-side path:
    cp /path/to/Caddyfile /path/to/Caddyfile.backup

6. Add the HTTPS reverse-proxy configuration
    Edit the file:
    nano /path/to/Caddyfile
    The final gbless.in configuration is:
    gbless.in {
        reverse_proxy 200.97.179.5:8081
    }

    This configuration does three things:
    Accepts HTTPS requests for gbless.in.
    Requests and renews the certificate automatically through Caddy.
    Proxies the request to the application running on VPS port 8081.

    The first configuration used the container name:
    gbless.in {
        reverse_proxy gbless-academy-journal:80
    }

    That produced:
    HTTP/2 502
    The reason was that Caddy and the application container were not connected to the same Docker network, so Caddy could not resolve gbless-academy-journal.

    The working configuration uses the VPS address and published port instead:
    gbless.in {
        reverse_proxy 200.97.179.5:8081
    }

    Save the file in nano:
    Ctrl + O
    Enter
    Ctrl + X

7. Validate the Caddy configuration
    Run:
    docker exec edora-frontend-caddy-1 caddy validate --config /etc/caddy/Caddyfile

    Caddy must report that the configuration is valid.

    If Caddy reports only:
    Caddyfile input is not formatted that is a formatting warning, not a configuration error.

    You can optionally format the file with:
    docker exec edora-frontend-caddy-1 caddy fmt --overwrite /etc/caddy/Caddyfile

8. Reload Caddy
    Reload the configuration without stopping the container:
    docker exec edora-frontend-caddy-1 caddy reload --config /etc/caddy/Caddyfile

    The successful reload output includes messages similar to:
    using config from file adapted config to JSON

9. Test HTTPS
Run:
curl -I https://gbless.in

The successful result was:
HTTP/2 200
server: Caddy

A 200 response confirms that:

DNS points to the VPS.
Port 443 is reachable.
Caddy has a valid HTTPS certificate.
Caddy can reach the application.

The application is responding through the domain.
Open the final website at:

https://gbless.in

Final Caddy configuration
The important final block is:


Copy
gbless.in {
    reverse_proxy 200.97.179.5:8081
}
The final request flow is:


Copy
Visitor
  ↓
https://gbless.in
  ↓
Caddy on VPS port 443
  ↓
Application on VPS port 8081
  ↓
gbless-academy-journal
The current setup is working. The application’s direct port 8081 is still publicly exposed, while normal visitors use the secure HTTPS address on port 443.