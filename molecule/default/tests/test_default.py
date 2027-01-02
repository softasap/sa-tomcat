import os

import testinfra.utils.ansible_runner

testinfra_hosts = testinfra.utils.ansible_runner.AnsibleRunner(
    os.environ['MOLECULE_INVENTORY_FILE']).get_hosts('all')


def test_hosts_file(host):
    f = host.file('/etc/hosts')

    assert f.exists
    assert f.user == 'root'
    assert f.group == 'root'


def test_tomcat_layout(host):
    # deb/EL layout (alpine uses the tarball path under /opt and is
    # authoritatively checked by verify.yml)
    assert host.file('/etc/tomcat10/server.xml').exists or \
        host.file('/etc/tomcat/server.xml').exists


def test_tomcat_port_listening(host):
    assert host.socket(f'tcp://0.0.0.0:8080').is_listening
