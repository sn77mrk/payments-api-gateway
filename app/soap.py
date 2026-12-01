"""A small SOAP 1.1 interface (document/literal) next to the REST API, parsed with lxml."""
from lxml import etree

NS = "http://example.com/payments/v1"
SOAP = "http://schemas.xmlsoap.org/soap/envelope/"

WSDL = f"""<?xml version="1.0" encoding="UTF-8"?>
<definitions xmlns="http://schemas.xmlsoap.org/wsdl/" xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
             xmlns:tns="{NS}" xmlns:xsd="http://www.w3.org/2001/XMLSchema" targetNamespace="{NS}" name="PaymentsService">
  <types><xsd:schema targetNamespace="{NS}" elementFormDefault="qualified">
    <xsd:element name="CreatePaymentRequest"><xsd:complexType><xsd:sequence>
      <xsd:element name="IdempotencyKey" type="xsd:string"/><xsd:element name="DebtorIban" type="xsd:string"/>
      <xsd:element name="CreditorIban" type="xsd:string"/><xsd:element name="Amount" type="xsd:decimal"/>
      <xsd:element name="Currency" type="xsd:string"/></xsd:sequence></xsd:complexType></xsd:element>
    <xsd:element name="CreatePaymentResponse"><xsd:complexType><xsd:sequence>
      <xsd:element name="PaymentId" type="xsd:int"/><xsd:element name="Status" type="xsd:string"/></xsd:sequence></xsd:complexType></xsd:element>
    <xsd:element name="GetPaymentStatusRequest"><xsd:complexType><xsd:sequence>
      <xsd:element name="PaymentId" type="xsd:int"/></xsd:sequence></xsd:complexType></xsd:element>
    <xsd:element name="GetPaymentStatusResponse"><xsd:complexType><xsd:sequence>
      <xsd:element name="Status" type="xsd:string"/></xsd:sequence></xsd:complexType></xsd:element>
  </xsd:schema></types>
  <message name="CreatePaymentIn"><part name="body" element="tns:CreatePaymentRequest"/></message>
  <message name="CreatePaymentOut"><part name="body" element="tns:CreatePaymentResponse"/></message>
  <message name="GetPaymentStatusIn"><part name="body" element="tns:GetPaymentStatusRequest"/></message>
  <message name="GetPaymentStatusOut"><part name="body" element="tns:GetPaymentStatusResponse"/></message>
  <portType name="PaymentsPort">
    <operation name="CreatePayment"><input message="tns:CreatePaymentIn"/><output message="tns:CreatePaymentOut"/></operation>
    <operation name="GetPaymentStatus"><input message="tns:GetPaymentStatusIn"/><output message="tns:GetPaymentStatusOut"/></operation>
  </portType>
  <binding name="PaymentsBinding" type="tns:PaymentsPort"><soap:binding style="document" transport="http://schemas.xmlsoap.org/soap/http"/>
    <operation name="CreatePayment"><soap:operation soapAction="CreatePayment"/><input><soap:body use="literal"/></input><output><soap:body use="literal"/></output></operation>
    <operation name="GetPaymentStatus"><soap:operation soapAction="GetPaymentStatus"/><input><soap:body use="literal"/></input><output><soap:body use="literal"/></output></operation>
  </binding>
  <service name="PaymentsService"><port name="PaymentsPort" binding="tns:PaymentsBinding"><soap:address location="/soap/payments"/></port></service>
</definitions>"""


def parse_request(xml: bytes) -> tuple[str, dict]:
    parser = etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=False)  # no XXE
    root = etree.fromstring(xml, parser)
    body = root.find(f"{{{SOAP}}}Body")
    if body is None or len(body) == 0:
        raise ValueError("SOAP Body is missing")
    op = body[0]
    name = etree.QName(op).localname
    return name, {etree.QName(c).localname: (c.text or "").strip() for c in op}


def envelope(inner: str) -> bytes:
    return (f'<?xml version="1.0" encoding="UTF-8"?><soap:Envelope xmlns:soap="{SOAP}" xmlns:p="{NS}">'
            f"<soap:Body>{inner}</soap:Body></soap:Envelope>").encode()


def response(op: str, fields: dict) -> bytes:
    inner = "".join(f"<p:{k}>{v}</p:{k}>" for k, v in fields.items())
    return envelope(f"<p:{op}Response>{inner}</p:{op}Response>")


def fault(code: str, message: str) -> bytes:
    from xml.sax.saxutils import escape
    return envelope(f"<soap:Fault><faultcode>soap:Client</faultcode><faultstring>{escape(message)}</faultstring>"
                    f"<detail><p:ErrorCode>{escape(code)}</p:ErrorCode></detail></soap:Fault>")
