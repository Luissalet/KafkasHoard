"""Everyday papers, all invented, each with the days it must leave noted and with none it should not.

Most were written before the rules that read them, to find what was missing. Add yours here when Kafka reads one wrong."""

from datetime import date

import pytest
from helpers import run
from kafka_hoard.extract import scan

TODAY, CAME = date(2026, 12, 22), date(2026, 12, 21)

# name: (text, {day: words of its title})
PAPERS = {
    'nomina': ('Estudio Lindar, S.L.\nRECIBO INDIVIDUAL JUSTIFICATIVO DEL PAGO DE SALARIOS\nPeriodo de liquidación: del 1 al 30 de noviembre de 2026\nTrabajadora: Marina Soler Baeza\nTotal devengado 2.480,00\nTotal deducciones 494,60\nLíquido total a percibir 1.985,40\nFecha: 30 de noviembre de 2026',
        {}),
    'cita-medica': ('Hospital de Valdemar\nServicio de Oftalmología\nLe comunicamos su cita médica:\nPaciente: Marina Soler Baeza\nFecha: 14/01/2027\nHora: 09:20\nConsulta 12, planta 2\nEn caso de no poder acudir avise al 900 000 000 con 48 horas de antelación.',
        {date(2027, 1, 14): 'Cita con Hospital de Valdemar, 9:20'}),
    'ibi': ('AYUNTAMIENTO DE VALDEMAR\nImpuesto sobre Bienes Inmuebles (IBI) 2027\nObjeto tributario: calle del Olivar 14, 3.º B\nReferencia 2027/IBI/00442\nImporte: 318,22 €\nPeriodo voluntario de pago: del 1 de marzo al 5 de mayo de 2027\nTranscurrido el plazo se exigirá con recargo.',
        {date(2027, 5, 5): 'Pago del IBI'}),
    'ivtm': ('AYUNTAMIENTO DE VALDEMAR\nImpuesto sobre Vehículos de Tracción Mecánica 2027\nMatrícula 0000 BBB\nImporte 68,40 €\nPlazo de ingreso en periodo voluntario: hasta el 31 de marzo de 2027',
        {date(2027, 3, 31): 'Pago del impuesto de circulación'}),
    'agua': ('Aguas de Valdemar\nFactura del servicio de agua n.º A-88120\nPeriodo de facturación: 01/10/2026 - 30/11/2026\nTotal factura 41,17 €\nFecha de cargo en cuenta: 04/01/2027',
        {date(2027, 1, 4): 'Pago de Aguas de Valdemar'}),
    'gimnasio': ('Gimnasio Ribera\nContrato de alta de socio\nFecha de alta: 2 de enero de 2027\nCuota mensual 32,00 €\nPermanencia de 6 meses\nPara darse de baja avise con 15 días de antelación.',
        {date(2027, 7, 2): 'Fin de la permanencia de Gimnasio Ribera'}),
    'biblioteca': ('Biblioteca Municipal de Valdemar\nResguardo de préstamo\nLa sombra del faro\nCuaderno de mareas\nFecha de préstamo: 15/12/2026\nDevolver antes del 05/01/2027',
        {date(2027, 1, 5): 'Devolver: Biblioteca Municipal de Valdemar'}),
    'paquete': ('Oficina postal\nAviso de llegada\nEnvío PK00X1234567\nPuede recogerlo en la oficina de la calle Mayor, 3 hasta el 8 de enero de 2027.\nHorario de 8:30 a 20:30',
        {date(2027, 1, 8): 'Recoger el envío'}),
    'cupon': ('Hogar Plaza\nVale regalo 25,00 €\nCódigo HP-7781\nVálido hasta el 31/03/2027',
        {date(2027, 3, 31): 'Caduca el vale de Hogar Plaza'}),
    'devolucion': ('Textil Aurora\nFactura simplificada 41\n20/12/2026 12:10\nAbrigo lana gris 89,90\nTOTAL 89,90 €\nDispone de 30 días para cambios y devoluciones con este ticket.',
        {date(2027, 1, 19): 'Último día para devolver: Abrigo lana gris', date(2029, 12, 20): 'Fin de la garantía de Abrigo lana gris'}),
    'boda': ('Nos casamos\nElena y Tomás\nte invitan a su boda el sábado 22 de mayo de 2027 a las 18:00 h\nFinca Los Almendros, Valdemar\nConfirma tu asistencia antes del 15 de abril de 2027',
        {date(2027, 4, 15): 'Contestar: Elena y Tomás', date(2027, 5, 22): 'Boda: Elena y Tomás, 18:00'}),
    'cole': ('CEIP Las Dunas\nCircular a las familias\nExcursión al acuario el 28 de enero de 2027.\nImporte 12,00 €. La autorización firmada y el pago deben entregarse antes del 20 de enero de 2027.',
        {date(2027, 1, 20): 'Pago a CEIP Las Dunas'}),
    'cocheseguro': ('Mutua Alborada\nSeguro de automóvil\nPóliza 77-120933\nMatrícula 0000 BBB\nPeriodo de cobertura: desde el 01/03/2026 hasta el 28/02/2027\nPrima total 312,40 €',
        {date(2027, 1, 28): 'Último día para cancelar la renovación de Mutua Alborada', date(2027, 2, 28): 'Renovación de Mutua Alborada'}),
    'internet-mail': ('Hola Marina:\nTu suscripción a Tonalia Música se renovará el 11 de enero de 2027 por 10,99 € al mes.\nPuedes cancelarla cuando quieras desde tu cuenta.',
        {date(2027, 1, 11): 'Pago de Tonalia Música'}),
    'receta': ('Receta médica\nCentro de Salud Olivar\nIbuprofeno 600 mg, 1 cada 8 horas durante 7 días\nFecha de prescripción 18/12/2026\nVálida hasta 28/12/2026',
        {date(2026, 12, 28): 'Caduca la receta de Centro de Salud Olivar'}),
    'pasaporte': ('PASAPORTE\nREINO DE ESPAÑA\nApellidos SOLER BAEZA\nNombre MARINA\nFecha de expedición 12 06 2017\nFecha de caducidad 12 06 2027\nPasaporte No. XXX000000',
        {date(2027, 6, 12): 'Caduca el pasaporte'}),
    'requerimiento': ('Agencia Tributaria\nRequerimiento\nExpediente 2026REQ000771\nSe le requiere para que en el plazo de diez días hábiles, contados desde el siguiente al de recepción de esta notificación, aporte la documentación.\nFecha de notificación: 18/12/2026',
        {date(2027, 1, 5): 'Contestar al requerimiento: Agencia Tributaria'}),
    'comunidad-recibo': ('Comunidad de propietarios Olivar 14\nRecibo de cuota ordinaria\nMes: enero de 2027\nImporte 55,00 €\nSe cargará en su cuenta el 5 de enero de 2027',
        {date(2027, 1, 5): 'Pago de Comunidad de propietarios Olivar 14'}),
    'presupuesto': ('Reformas Tejar\nPresupuesto 2026-118\nFecha: 17/12/2026\nPintura de salón y pasillo\nTotal 1.240,00 € IVA incluido\nValidez del presupuesto: 30 días',
        {date(2027, 1, 16): 'Caduca el presupuesto de Reformas Tejar'}),
    'factura-emitida-en': ('Nimbus Hosting Ltd\nInvoice NH-20118\nInvoice date: 12/15/2026\nDue date: January 14, 2027\nAmount due: £48.00',
        {date(2027, 1, 14): 'Pago de Nimbus Hosting Ltd'}),
    'dentista': ('Clínica Dental Sonríe\nHola Marina, te recordamos tu cita el martes 12 de enero a las 17:30.\nSi no puedes venir, llámanos.',
        {date(2027, 1, 12): 'Cita con Clínica Dental Sonríe, 17:30'}),
    'oposicion': ('Universidad de Valdemar\nMatrícula del curso de adaptación\nPlazo de matrícula: del 7 al 15 de enero de 2027\nTasa 45,00 €',
        {date(2027, 1, 15): 'Último día de inscripción: Universidad de Valdemar'}),
    'certificado': ('Electro Valdemar\nCertificado de garantía\nProducto: Frigorífico Norda 300\nFecha de compra: 10/12/2026\nGarantía de 5 años en el motor',
        {date(2031, 12, 10): 'Fin de la garantía de Frigorífico Norda 300'}),
    'extracto': ('Banco del Llano\nExtracto de cuenta\nPeriodo 01/11/2026 a 30/11/2026\nSaldo inicial 1.200,00\nSaldo final 1.422,18',
        {}),
    'basuras': ('AJUNTAMENT DE VALLSECA\nTasa por recogida de basuras. Ejercicio 2027\nTitular: Pau Riera Font\nImporte: 96,50 €\nPuede pagarse sin recargo hasta el 30 de abril de 2027 en cualquier entidad colaboradora.',
        {date(2027, 4, 30): 'basuras'}),
    'taller': ('Talleres Norte\nResguardo de depósito n.º 2210\nBicicleta plegable. Cambio de cadena.\nLista a partir del 29/12/2026.\nPlazo máximo de recogida: 15 días.',
        {}),
    'dentista-en': ('Bright Smile Dental\nReminder: your appointment is on Tuesday, January 19 at 4:15 pm.\nPlease call us if you cannot make it.',
        {date(2027, 1, 19): 'Bright Smile'}),
    'itv-cita': ('ITV Valmora\nConfirmación de cita previa\nMatrícula 0000 BBB\nFecha: 21/01/2027 Hora: 11:45\nLocalizador 55A2\nTraiga la ficha técnica y el permiso de circulación.',
        {date(2027, 1, 21): 'Cita'}),
    'beca': ('Fundación Horizonte\nConvocatoria de becas de música 2027\nLas solicitudes se presentarán en la sede electrónica hasta el 12 de febrero de 2027.\nDotación: 1.500 €',
        {date(2027, 2, 12): ''}),
    'concurso': ('Editorial Cárabo\nPremio de relato corto\nExtensión máxima: 10 páginas.\nPlazo de entrega de originales: del 1 de enero al 28 de febrero de 2027.\nDotación 2.000 €',
        {date(2027, 2, 28): ''}),
    'vuelo': ('Aerolínea Cierzo\nReserva confirmada K7PQ2M\nVLC - BLQ\nSalida: 13/03/2027 07:40\nLlegada: 13/03/2027 09:35\nPasajera: Marina Soler\nTotal 214,60 €',
        {date(2027, 3, 13): '7:40'}),
    'hotel-en': ('Harbour View Hotel\nBooking confirmation 77121\nCheck-in: 14 March 2027 from 15:00\nCheck-out: 17 March 2027\n3 nights, double room\nTotal £312.00',
        {date(2027, 3, 14): 'Harbour'}),
    'teatro': ('Teatro Principal\nLa casa de los espejos\nViernes 5 de febrero de 2027, 20:00 h\nPatio de butacas. Fila 6 Butaca 14\nPrecio 22,00 €',
        {date(2027, 2, 5): '20:00'}),
    'luz-aviso': ('Luz del Llano Energía\nEstimada clienta:\nTiene pendiente de pago la factura de noviembre, por 83,12 €. Para evitar la suspensión del suministro, pague antes del 11 de enero.\nGracias.',
        {date(2027, 1, 11): ''}),
    'cursillo': ('Escuela Municipal de Idiomas\nCarta de pago\nCurso de italiano A2\nImporte 96,00 €\nFecha límite de pago: 15/01/2027',
        {date(2027, 1, 15): ''}),
    'prestamo-banco': ('Banco del Llano\nCuadro de amortización del préstamo personal 88-1\nCapital pendiente 4.200,00 €\nPróxima cuota: 05/01/2027, 141,20 €',
        {date(2027, 1, 5): ''}),
    'garantia-movil': ('Bazar Oriente\nTicket 902\n21/12/2026\nCargador rápido USB-C 24,90\nTotal 24,90 €\nCambios y devoluciones: 14 días con el ticket.',
        {date(2027, 1, 4): 'devolver', date(2029, 12, 21): 'garantía'}),
    'renta': ('Agencia Tributaria\nComunicación de devolución\nLe informamos de que se ha acordado la devolución de 214,33 € correspondiente al ejercicio 2025.\nFecha: 10 de diciembre de 2026',
        {}),
    'boletin': ('Boletín del barrio\nEl mercadillo se celebró el 12 de diciembre de 2026 con gran asistencia. La asociación prepara ya la cabalgata.',
        {}),
    'factura-pagada': ('Imprenta Dosmares\nFactura F-2026/0850\nFecha: 02/12/2026\nTotal 60,00 €\nPagada con tarjeta el 02/12/2026. Gracias.',
        {}),
    'alquiler-fin': ('Inmuebles Tejada, S.L.\nLe comunicamos que no renovaremos el contrato de arrendamiento, que finaliza el 31 de marzo de 2027. Deberá dejar libre la vivienda antes de esa fecha.',
        {date(2027, 3, 31): ''}),
    'vacuna': ('Clínica Veterinaria Las Dunas\nCartilla de Nube (gata)\nVacuna trivalente: 14/12/2026\nPróxima vacuna: 14/12/2027',
        {date(2027, 12, 14): ''}),
    'dni-cita': ('Ministerio del Interior\nCita previa para renovación del DNI\nOficina: Comisaría de Valdemar\nDía 19 de enero de 2027, a las 10:35 horas\nDocumentación: una fotografía reciente y el DNI anterior.',
        {date(2027, 1, 19): '10:35'}),
    'cumple': ('¡Leo cumple 7 años!\nTe esperamos en su fiesta el sábado 16 de enero, de 17:00 a 20:00.\nParque de bolas Tobogán, Valdemar.\nConfirma antes del 10 de enero.',
        {date(2027, 1, 10): '', date(2027, 1, 16): '17:00'}),
    'seguro-viaje': ('Mutua Alborada\nSeguro de viaje. Póliza V-3321\nCobertura del 13/03/2027 al 17/03/2027\nPrima 18,20 €',
        {}),
    'contrato-luz': ('Luz del Llano Energía S.A.\nContrato de suministro eléctrico\nCUPS ES0000000000000000XX\nFecha de alta: 10/12/2026\nSin permanencia.\nPrecio de la energía 0,14 €/kWh',
        {}),
    'jury': ('Riverside County Court\nJury Summons\nYou must report on Monday, February 8, 2027 at 8:30 am.\nReturn the questionnaire by January 15, 2027.',
        {date(2027, 1, 15): '', date(2027, 2, 8): ''}),
    'abono': ('Ferrocarriles de Levante\nAbono mensual zona A\nVálido del 01/01/2027 al 31/01/2027\nPrecio 40,00 €',
        {date(2027, 1, 31): ''}),
    'colegio-medico': ('Centro Médico Olivar\nResguardo de cita\nEspecialidad: Dermatología\nDoctora: P. Requena\n25-01-2027 a las 12.40 h\nAcuda con diez minutos de antelación.',
        {date(2027, 1, 25): '12:40'}),
    'resultados': ('Laboratorio Central\nSus resultados estarán disponibles a partir del 4 de enero de 2027.\nPuede recogerlos con este resguardo.',
        {}),
    'hacienda-aplazamiento': ('Agencia Tributaria\nAcuerdo de concesión de fraccionamiento\nExpediente 2026FR0099\nPlazos:\n1.º 20/01/2027 118,40 €\n2.º 20/02/2027 118,90 €\n3.º 20/03/2027 119,40 €',
        {date(2027, 1, 20): '', date(2027, 2, 20): '', date(2027, 3, 20): ''}),
    'seg-social': ('Tesorería General de la Seguridad Social\nReclamación de deuda\nImporte 294,00 €\nDebe efectuar el ingreso antes del 31 de enero de 2027.',
        {date(2027, 1, 31): ''}),
    'votar': ('Oficina del Censo Electoral\nTarjeta censal\nElecciones municipales: domingo 23 de mayo de 2027\nColegio electoral: CEIP Las Dunas. Sección 004 Mesa B\nHorario de 9:00 a 20:00 horas',
        {date(2027, 5, 23): ''}),
    'concierto-qr': ('ENTRADA\nOrquesta del Puerto\nSábado, 20 de febrero de 2027\nApertura de puertas 19:30\nInicio 20:30\nTeatro Principal\nPlatea fila 7 butaca 12\nLocalizador 88120',
        {date(2027, 2, 20): '20:30'}),
    'autobus': ('Autobuses Ribera\nBillete ida y vuelta\nIda: 08/01/2027 09:15 Valdemar - Puerto\nVuelta: 10/01/2027 18:30 Puerto - Valdemar\nTotal 22,00 €',
        {date(2027, 1, 8): '9:15', date(2027, 1, 10): '18:30'}),
    'obra': ('Reformas Tejar\nHola Marina, empezamos la obra el lunes 11 de enero a las 8 de la mañana.\nQuedan pendientes 620,00 € a la entrega.',
        {date(2027, 1, 11): '8:00'}),
    'piscina': ('Polideportivo Municipal\nInscripción a natación, segundo trimestre\nInscripciones: del 7 al 13 de enero de 2027\nCuota trimestral 45,00 €',
        {date(2027, 1, 13): ''}),
    'paqueteria': ('Mensajería Rayo\nNo te hemos encontrado en casa.\nTienes tu paquete en el punto de recogida Papelería Sol.\nDispones hasta el 29/12/2026 para recogerlo.\nCódigo 4471',
        {date(2026, 12, 29): 'ecoger'}),
    'garaje': ('Contrato de alquiler de plaza de garaje\nArrendador: Pau Riera Font. Arrendataria: Marina Soler Baeza.\nDuración de un año desde el 1 de enero de 2027.\nRenta 65,00 € al mes, a pagar en los cinco primeros días de cada mes.',
        {date(2027, 1, 5): '', date(2027, 12, 31): ''}),
    'revista': ('Revista El Faro\nTu suscripción anual termina el 28 de febrero de 2027.\nRenueva por 39,00 € al año.',
        {date(2027, 2, 28): ''}),
    'carnet': ('Biblioteca Municipal de Valdemar\nCarné de lectora\nMarina Soler Baeza\nVálido hasta 30/09/2028',
        {date(2028, 9, 30): 'carné'}),
    'caldera': ('Gas del Llano\nRevisión de la caldera\nFecha de la revisión: 02/12/2026\nPróxima revisión: diciembre de 2028\nResultado: correcto',
        {}),
    'acta': ('Comunidad de propietarios Olivar 14\nActa de la junta celebrada el 3 de diciembre de 2026\nSe aprueba la derrama de 135,00 € por vivienda, a pagar antes del 15 de febrero de 2027.',
        {date(2027, 2, 15): ''}),
    'menu': ('Restaurante El Muelle\nReserva confirmada\nJueves 31 de diciembre, 21:00\n4 personas a nombre de Marina\nCena de Nochevieja 65 € por persona',
        {date(2026, 12, 31): '21:00'}),
    'cambio-tarifa': ('Nubia Telecom\nEstimada clienta: a partir del 1 de febrero de 2027 el precio de su tarifa pasará a 42,90 € al mes. Puede darse de baja sin coste hasta el 31 de enero de 2027.',
        {date(2027, 1, 31): ''}),
    'declaracion': ('Ayuntamiento de Valdemar\nPadrón municipal\nCertificado de empadronamiento\nMarina Soler Baeza figura inscrita en calle del Olivar 14\nValdemar, 9 de diciembre de 2026\nEste certificado tiene una validez de tres meses.',
        {date(2027, 3, 9): ''}),
    'loteria': ('Lotería de Navidad\nSorteo del 22 de diciembre de 2026\nNúmero 00000 Serie 12 Fracción 3\n20 €',
        {}),
    'tique-super': ('Supermercado Plaza\n21/12/2026 19:02\nTurrón 4,95\nLeche 0,95\nTOTAL 5,90 €\nDevoluciones en 30 días con ticket',
        {}),
    'libro-ing': ('Harbour Library\nLoan receipt\nTide Notebook\nBorrowed: 20 December 2026\nDue back: 10 January 2027',
        {date(2027, 1, 10): ''}),
    'curso-online': ('Escuela Horizonte\nConfirmación de matrícula\nCurso: Acuarela para principiantes\nInicio: 18 de enero de 2027, 18:00 h\nFin: 22 de marzo de 2027\nPagado: 120,00 €',
        {date(2027, 1, 18): '18:00'}),
    'extracto-mov': ('Banco del Llano\nMovimientos de la cuenta\n28/12/2026 -31,20 € Supermercado Plaza\n29/12/2026 -14,99 € Cinemar\n30/12/2026 1.985,40 € Nómina\nSaldo 4.120,11 €',
        {}),
    'tique-horario': ('Ferretería La Llave\nTicket 45\n19/12/2026 11:20\nTaladro percutor 750 W 110,75\nTOTAL 110,75 €\nHorario de Navidad: 24 y 31 de diciembre de 9:00 a 14:00',
        {date(2029, 12, 19): 'Taladro'}),
    'albaran': ('Mercancías Sur\nAlbarán de entrega 5521\nFecha: 18/12/2026\n2 cajas de papel 80 g\nRecibido por: M. Soler',
        {}),
    'informe-medico': ('Hospital de Valdemar\nInforme de alta\nIngreso: 02/12/2026\nAlta: 05/12/2026\nEvolución favorable. Control por su médico de cabecera.',
        {}),
    'condiciones': ('Cinemar\nCondiciones de uso\nÚltima actualización: 1 de diciembre de 2026\nPuedes cancelar tu suscripción en cualquier momento. Las devoluciones se tramitan en 14 días.',
        {}),
    'promo': ('Hogar Plaza\n¡Rebajas! Hasta el 31 de enero de 2027, un 30 % en textil. Ven a vernos.',
        {}),
    'programa': ('Centro Cultural Valdemar\nProgramación de enero\nJueves 14 de enero de 2027, 19:00 h: charla sobre faros\nJueves 21 de enero de 2027, 19:00 h: cine fórum',
        {}),
    'poliza-larga': ('Mutua Alborada\nSeguro de hogar. Póliza H-22817\nTomadora: Marina Soler Baeza\nEfecto: 01/02/2026. Vencimiento: 31/01/2027\nPrima total 188,00 €',
        {date(2026, 12, 31): 'cancelar', date(2027, 1, 31): 'enovación'}),
    'multa-parking': ('Ayuntamiento de Valdemar\nBoletín de denuncia 77120\nInfracción: estacionamiento en zona azul sin tique\nFecha de la infracción: 14/12/2026\nFecha de notificación: 21/12/2026\nImporte 60,00 €. Con reducción del 50 %: 30,00 €\nPlazo de 20 días naturales para pagar con reducción o alegar.',
        {date(2027, 1, 11): ''}),
    'gas-domiciliado': ('Gas del Llano\nFactura G-771\nPeriodo: 12/10/2026 a 11/12/2026\nTotal 48,10 €\nSe cargará en su cuenta a partir del 3 de enero de 2027',
        {date(2027, 1, 3): 'Pago'}),
    'libro-reclam': ('Oficina Municipal de Consumo\nRegistro de reclamación 2026/881\nFecha de entrada: 15/12/2026\nLa empresa dispone de un mes para contestar.',
        {}),
    'boleto-avion-en': ('Skyline Air\nE-ticket receipt\nPassenger: M SOLER\nFlight SK 442\nDeparture: 02 April 2027 06:55\nArrival: 02 April 2027 09:10\nTotal EUR 188.20',
        {date(2027, 4, 2): '6:55'}),
    'revision-coche': ('Talleres Norte\nFactura 91\nFecha: 15/12/2026\nCambio de aceite y filtros 89,00\nTOTAL 107,69 €\nPróxima revisión: 15/12/2027 o 15.000 km',
        {date(2027, 12, 15): 'revisión'}),
    'fianza': ('Inmuebles Tejada, S.L.\nRecibo de fianza\nHemos recibido de Marina Soler Baeza 820,00 € en concepto de fianza.\nValdemar, 14 de diciembre de 2026',
        {}),
    'examen': ('Escuela Municipal de Idiomas\nConvocatoria de examen\nNivel A2 de italiano\nFecha: 29 de enero de 2027\nHora: 16:30. Aula 4\nTraiga su DNI.',
        {date(2027, 1, 29): '16:30'}),
    'donacion': ('Fundación Horizonte\nCertificado de donación\nImporte donado en 2026: 60,00 €\nVálido a efectos de la declaración de la renta.\nValdemar, 20 de diciembre de 2026',
        {}),
    'cita-cambio': ('Peluquería Nácar\nHola, tu cita del 23 de diciembre pasa al 28 de diciembre a las 18:30. ¡Gracias!',
        {date(2026, 12, 28): '18:30'}),
    'garantia-ext': ('Electro Valdemar\nCertificado de garantía ampliada\nProducto: Televisor Norda 43\nFecha de compra: 21/12/2026\nCobertura: 5 años desde la fecha de compra',
        {date(2031, 12, 21): 'Televisor'}),
    'wifi': ('Cafetería La Estación\nWifi: estacion-clientes\nClave: valida hasta las 23:59 del 22/12/2026',
        {}),
    'matricula-uni': ('Universidad de Valdemar\nLiquidación de matrícula 2026-2027\nPago fraccionado\nPrimer plazo 10/10/2026 312,00 €\nSegundo plazo 15/01/2027 312,00 €\nTercer plazo 15/03/2027 312,00 €',
        {date(2027, 1, 15): '', date(2027, 3, 15): ''}),
    'notaria': ('Notaría R. Vidal\nLe esperamos el miércoles 13 de enero de 2027, a las 11:00, para la firma de la escritura. Traiga su DNI.',
        {date(2027, 1, 13): '11:00'}),
    'campamento': ('Club de Montaña\nSalida a la sierra\n6 y 7 de febrero de 2027\nInscripción: 35 €. Apúntate antes del 25 de enero.',
        {date(2027, 1, 25): ''}),
}


# name: (text, kind or kinds it may be, who sends it, amount, the day it was written or None when the paper does not say it plainly, {day: words of its title})
# Papers that are hard to read: several amounts and dates, columns, money that comes back, other languages, what a scan gets wrong.
HARD = {
    'tique-dto': ('DROGUERÍA EL TRÉBOL\nC/ Mayor 14, 00000 Valdemar\nNIF B00000000\nFACTURA SIMPLIFICADA T-2026/10442\n18/12/2026 18:41 Caja 3\nDetergente 3 L 2 x 7,95 15,90\nDto. 2.ª unidad 50% -3,98\nSuavizante 4,20\nBolsas de basura 1,99\nSUBTOTAL 18,11\nDescuento socio -2,00\nTOTAL A PAGAR 16,11 €\nEntregado 20,00\nCambio 3,89\nAhorro total 5,98 €\nIVA 21% Base 13,31 Cuota 2,80',
        'receipt', 'Droguería el Trébol', 16.11, '2026-12-18', {}),
    'tique-iva-tabla': ('Supermercado Plaza\nFactura simplificada 0044-118\n19/12/2026 10:12\nAceite 5 L 32,50\nArroz 1,90\nFregona 12,10\nTIPO   BASE   CUOTA   TOTAL\n4%   33,08   1,32   34,40\n21%   10,00   2,10   12,10\nTOTAL   46,50\nTARJETA ****0000   46,50\nPuntos acumulados 1.240',
        'receipt', 'Supermercado Plaza', 46.5, '2026-12-19', {}),
    'tique-rebaja': ('Deportes Cumbre\nTicket 0091-332\nFecha 19-12-2026 Hora 12:03\nZapatillas de montaña T42 89,95\nRebaja 20% -17,99\nTOTAL EUR 71,96\nCambios en 15 días con ticket',
        'receipt', 'Deportes Cumbre', 71.96, '2026-12-19', {date(2027, 1, 3): 'Zapatillas', date(2029, 12, 19): 'Zapatillas'}),
    'tique-restaurante': ('Restaurante El Muelle\nFactura simplificada 7718\n20.12.2026 15:22 Mesa 4\n2 Menú del día 29,00\n1 Botella de vino 14,50\n2 Café solo 5,00\nTOTAL 48,50 €\nPor persona (2) 24,25 €\nPropina no incluida',
        'receipt', 'Restaurante El Muelle', 48.5, '2026-12-20', {}),
    'gasolinera': ('Estación de servicio Ribera\nRecibo de compra\n17/12/2026 08:02\nSurtidor 4 Sin plomo 95\nLitros 38,12\nPrecio/L 1,479 €\nImporte 56,38 €\nIVA incluido 9,78 €\nMatrícula 0000 BBB',
        'receipt', 'Estación de servicio Ribera', 56.38, '2026-12-17', {}),
    'luz': ('Luz del Llano Energía S.A.\nFACTURA DE ELECTRICIDAD\nN.º de factura: LL26-1188201\nFecha de emisión: 15 de diciembre de 2026\nPeriodo de consumo: 12/11/2026 a 11/12/2026\nCUPS ES0000000000000000XX\nPor potencia contratada 12,41 €\nPor energía consumida 38,77 €\nDescuento por fidelidad -4,10 €\nImpuesto de la electricidad 2,41 €\nAlquiler de equipos de medida 0,81 €\nIVA 21 % 10,56 €\nTOTAL IMPORTE FACTURA 60,86 €\nFecha de cargo: 29 de diciembre de 2026\nCoste medio diario 2,03 €\nImporte acumulado en el último año 642,18 €\nFecha final del contrato de suministro: 14/06/2027 (prórroga anual automática)',
        'bill', 'Luz del Llano Energía S.A.', 60.86, '2026-12-15', {date(2026, 12, 29): 'Pago'}),
    'agua': ('AGUAS DE VALDEMAR\nFactura del servicio de agua\nFecha de emisión 10/12/2026   N.º factura 26-44710\nLectura anterior 14/10/2026 1.204 m3\nLectura actual 09/12/2026 1.219 m3\nCuota de servicio 9,12\nConsumo 15 m3 11,40\nCanon de saneamiento 6,03\nIVA 10 % 2,66\nTotal a pagar 29,21 €\nFecha límite de pago 08/01/2027\nPasada esa fecha se aplicará un recargo de 3,01 €',
        'bill', 'Aguas de Valdemar', 29.21, '2026-12-10', {date(2027, 1, 8): 'Pago'}),
    'telefono': ('Nubia Telecom S.L.\nFactura NT-88201\nFecha de factura 01/12/2026\nPeriodo de facturación: del 1 al 30 de noviembre de 2026\nCuotas mensuales 35,00\nLlamadas 1,12\nServicios de terceros 4,99\nDescuento promocional hasta el 30/06/2027 -10,00\nBase imponible 31,11\nIVA (21 %) 6,53\nTotal a pagar 37,64 €\nTe quedan 14 cuotas de 12,00 € de tu móvil\nFecha de cargo 05/12/2026',
        'bill', 'Nubia Telecom S.L.', 37.64, '2026-12-01', {}),
    'gas': ('Gas del Llano\nFactura G-90412 de gas natural\nEmitida el 16/12/2026\nImporte de facturas anteriores pendientes 0,00 €\nTérmino fijo 8,90 €\nTérmino variable 41,02 €\nTotal factura 49,92 €\nSe cargará en su cuenta el 4 de enero de 2027\nPróxima lectura prevista: 12/02/2027',
        'bill', 'Gas del Llano', 49.92, '2026-12-16', {date(2027, 1, 4): 'Pago'}),
    'abono-nota': ('Sonido Claro, S.L.\nNOTA DE ABONO AB-1180\nRectifica la factura F-2026/771 de 30/11/2026\nFecha: 17/12/2026\nAuriculares cerrados -49,90 €\nTotal a su favor -49,90 €\nEl reembolso se hará en un plazo de 14 días en la misma tarjeta.',
        'invoice', 'Sonido Claro S.L.', 49.9, '2026-12-17', {}),
    'tique-devolucion': ('Textil Aurora\nTICKET DE DEVOLUCIÓN 771\n20/12/2026 13:15\nAbrigo lana gris -89,90\nTOTAL -89,90 €\nReembolsado en tarjeta ****0000',
        'receipt', 'Textil Aurora', 89.9, '2026-12-20', {}),
    'vale-devolucion': ('Textil Aurora\nVALE POR DEVOLUCIÓN 0032\nFecha: 19/12/2026\nImporte del vale: 34,95 €\nVálido hasta el 30/06/2027 en cualquiera de nuestras tiendas',
        'receipt|other', 'Textil Aurora', 34.95, '2026-12-19', {date(2027, 6, 30): 'vale'}),
    'invoice-uk': ('Brightline Studio Ltd\nINVOICE\nInvoice no: BL-2207\nIssue date: 10 Dec 2026\nPayment terms: 30 days\nDue date: 9 Jan 2027\nSubtotal £400.00\nVAT 20% £80.00\nTotal due £480.00',
        'invoice', 'Brightline Studio Ltd', 480.0, '2026-12-10', {date(2027, 1, 9): 'Pago'}),
    'invoice-us': ('Tall Pine Consulting LLC\nInvoice #10442\nDate: December 1, 2026\nDue: December 31, 2026\nDesign review, 10 h x $125.00\nSubtotal $1,250.00\nTax (0%) $0.00\nBalance due $1,250.00\nA late fee of $25.00 applies after the due date.',
        'invoice', 'Tall Pine Consulting LLC', 1250.0, '2026-12-01', {date(2026, 12, 31): 'Pago'}),
    'invoice-paid': ('Nimbus Hosting Ltd\nReceipt\nInvoice number NH-20190\nDate paid: December 18, 2026\nVPS small, December 2026 $24.00\nTotal $24.00\nAmount paid $24.00\nNext invoice: January 18, 2027',
        'receipt|invoice', 'Nimbus Hosting Ltd', 24.0, '2026-12-18', {}),
    'appointment-uk': ('Valley Health Clinic\nYour appointment has been booked\nPatient: M Soler   Date of birth: 03/05/1988\nDate: Wednesday 20 January 2027\nTime: 2:30pm\nLetter sent 15 December 2026',
        'other', 'Valley Health Clinic', None, None, {date(2027, 1, 20): '14:30'}),
    'facture': ('Librairie du Port SARL\n12 quai des Brumes\nFACTURE N° 2026-0981\nDate de facture : 8 décembre 2026\nTotal HT 120,00 €\nTVA 20 % 24,00 €\nTotal TTC 144,00 €\nÀ payer avant le 8 janvier 2027',
        'invoice', 'Librairie du Port SARL', 144.0, '2026-12-08', {date(2027, 1, 8): 'Pago'}),
    'facture-electricite': ("Électricité des Brumes\nVotre facture n° EB-55102\nDate d'émission : 14/12/2026\nPériode du 10/10/2026 au 09/12/2026\nAbonnement 21,30 €\nConsommation 410 kWh 36,20 €\nTaxes 5,90 €\nMontant à payer 63,40 €\nPrélèvement le 05/01/2027",
        'bill|invoice', 'Électricité des Brumes', 63.4, '2026-12-14', {date(2027, 1, 5): 'Pago'}),
    'billet-train-fr': ('Chemins de fer du Littoral\nBillet de train\nRéférence de dossier QX7PLM\nPassager : M SOLER\nDépart : 15/02/2027 08:12 Port-Brume\nArrivée : 15/02/2027 11:40 Valmer\nPrix 48,00 €',
        'receipt', 'Chemins de fer du Littoral', 48.0, None, {date(2027, 2, 15): '8:12'}),
    'quittance': ('Agence des Quais\nQUITTANCE DE LOYER\nPériode du 01/12/2026 au 31/12/2026\nLoyer 500,00 €\nCharges 40,00 €\nTotal 540,00 €\nReçu de M. Soler la somme de 540,00 €\nFait à Port-Brume, le 5 décembre 2026',
        'bill|receipt|other', 'Agence des Quais', 540.0, '2026-12-05', {}),
    'rdv-fr': ("Cabinet dentaire des Quais\nVotre rendez-vous est confirmé\nLe mardi 2 février 2027 à 9h30\nMerci de prévenir 48 heures à l'avance en cas d'empêchement.",
        'other', 'Cabinet dentaire des Quais', None, None, {date(2027, 2, 2): '9:30'}),
    'fatura-luz': ('Eletricidade Douro Novo, S.A.\nFatura n.º FT 2026/88120\nData de emissão: 9 de dezembro de 2026\nPeríodo de faturação: 5 de novembro a 4 de dezembro de 2026\nEnergia 38,20 €\nPotência contratada 9,07 €\nIVA 23 % 10,87 €\nTotal a pagar 58,14 €\nData limite de pagamento: 4 de janeiro de 2027',
        'bill|invoice', 'Eletricidade Douro Novo S.A.', 58.14, '2026-12-09', {date(2027, 1, 4): 'Pago'}),
    'fatura-recibo': ('Papelaria da Ponte, Lda\nFatura-recibo FR 2026/441\nData: 12/12/2026\nCadernos A5 4 x 3,50 14,00\nCaneta 1,20\nTotal 15,20 €\nPago com cartão\nObrigado pela sua visita',
        'invoice|receipt', 'Papelaria da Ponte Lda', 15.2, '2026-12-12', {}),
    'consulta-pt': ('Hospital da Ribeira\nMarcação de consulta\nUtente: Marina Soler\nA sua consulta de cardiologia está marcada para 18 de janeiro de 2027 às 10:40\nPiso 2, gabinete 7',
        'other', 'Hospital da Ribeira', None, None, {date(2027, 1, 18): '10:40'}),
    'multa-trafico': ('Jefatura Provincial de Tráfico de Valdemar\nNOTIFICACIÓN DE DENUNCIA\nN.º de expediente 00/000771-4\nMatrícula 0000 BBB\nHecho denunciado: circular a 94 km/h en vía limitada a 80 km/h\nFecha de la infracción: 24/11/2026\nImporte de la sanción: 200,00 €\nImporte con reducción del 50 %: 100,00 €\nPuntos a detraer: 0\nFecha de notificación: 17/12/2026\nDispone de 20 días naturales para el pago con reducción o para formular alegaciones.',
        'fine', 'Jefatura Provincial de Tráfico de Valdemar', 200.0, None, {date(2027, 1, 7): 'pagar'}),
    'multa-fecha': ('AYUNTAMIENTO DE VALDEMAR\nSanción de tráfico\nBoletín 2026-55120\nInfracción: estacionar en carga y descarga\nImporte 90,00 €\nImporte reducido 45,00 € si paga antes del 15/01/2027',
        'fine', 'Ayuntamiento de Valdemar', 90.0, None, {date(2027, 1, 15): ''}),
    'apremio': ('AYUNTAMIENTO DE VALDEMAR\nRecaudación\nPROVIDENCIA DE APREMIO\nExpediente 2026/AP/1180\nConcepto: tasa de vado 2025\nPrincipal 120,00 €\nRecargo de apremio 20 % 24,00 €\nIntereses 1,85 €\nTotal a ingresar 145,85 €\nPlazo de ingreso: hasta el 5 de enero de 2027',
        'official_notice|tax', 'Ayuntamiento de Valdemar', 145.85, None, {date(2027, 1, 5): ''}),
    'seguro-renueva': ('Mutua Alborada\nMarina, tu seguro de hogar se renueva\nPóliza H-228170\nPrima anual actual: 188,00 €\nNueva prima anual: 201,50 €\nFecha de renovación: 15/02/2027\nSi no deseas renovar avísanos con un mes de antelación.',
        'insurance', 'Mutua Alborada', 201.5, None, {date(2027, 1, 15): 'cancelar', date(2027, 2, 15): 'enovación'}),
    'seguro-fraccionado': ('Seguros Peña Clara, S.A.\nCondiciones particulares. Seguro de automóvil\nPóliza n.º 5512-0098\nTomador: M. Soler\nCobertura: responsabilidad civil hasta 50.000.000 €\nFranquicia 300,00 €\nVigencia desde el 01/01/2027 hasta el 31/12/2027\nPrima total anual 412,00 €',
        'insurance', 'Seguros Peña Clara S.A.', 412.0, None, {date(2027, 11, 30): 'cancelar', date(2027, 12, 31): 'enovación'}),
    'seguro-dental': ('Salud Valmora\nSeguro dental. Recibo de prima\nPóliza SV-11820\nPeriodo cubierto: 01/12/2026 - 31/12/2026\nPrima mensual 11,90 €\nRecibo cobrado el 02/12/2026',
        'insurance', 'Salud Valmora', 11.9, None, {}),
    'cita-tac': ('Hospital de Valdemar\nCITACIÓN\nPaciente: M. S. B.   F. nacimiento: 03/05/1988\nFecha de solicitud: 10/12/2026\nPrueba: ecografía abdominal\nFecha de la cita: 04/02/2027\nHora: 16:20\nAyunas de 6 horas. Sala 3, planta 1',
        'other', 'Hospital de Valdemar', None, '2026-12-10', {date(2027, 2, 4): '16:20'}),
    'cita-anulada': ('Clínica Olmo\nSu cita del 12/01/2027 a las 9:00 ha sido anulada por ausencia del doctor.\nNueva cita: 26/01/2027 a las 10:15\nDisculpe las molestias.',
        'other', 'Clínica Olmo', None, None, {date(2027, 1, 26): '10:15'}),
    'cita-sms': ('Centro de Salud Olivar: tiene cita con enfermería el jueves 07/01 a las 08:50. Para anular llame al 900000000',
        'other', 'Centro de Salud Olivar', None, None, {date(2027, 1, 7): '8:50'}),
    'audiencia': ('CONSEJERÍA DE VIVIENDA\nServicio de Ayudas al Alquiler\nExpediente AYU-2026-00412\nTRÁMITE DE AUDIENCIA\nSe le concede un plazo de quince días hábiles, a contar desde el siguiente al de la notificación, para formular alegaciones.\nFecha de notificación: 18/12/2026\nAyuda propuesta: 1.800,00 €',
        'official_notice', 'Consejería de Vivienda', None, None, {date(2027, 1, 13): ''}),
    'resolucion': ('Ayuntamiento de Valdemar\nRESOLUCIÓN\nExpediente 2026/LO/0081\nSe concede la licencia de obra menor solicitada el 02/11/2026.\nContra esta resolución puede interponer recurso de reposición en el plazo de un mes o recurso contencioso-administrativo en el de dos meses, desde el día siguiente a su notificación.\nNotificado el 15/12/2026',
        'official_notice', 'Ayuntamiento de Valdemar', None, None, {date(2027, 1, 15): '', date(2027, 2, 15): ''}),
    'empleo': ('Servicio Público de Empleo\nDocumento de renovación de la demanda\nFecha de inscripción: 14/10/2026\nPróxima renovación: 14/01/2027\nLa no renovación en la fecha indicada supone la baja de la demanda.',
        'other|official_notice|subscription', 'Servicio Público de Empleo', None, None, {date(2027, 1, 14): ''}),
    'fibra-permanencia': ('Nubia Telecom S.L.\nCONTRATO DE SERVICIOS\nContrato n.º 7781-A\nFecha de alta: 15/12/2026\nFibra 600 Mb. Cuota mensual 29,90 €\nCompromiso de permanencia: 12 meses\nPenalización máxima por baja anticipada: 120,00 €',
        'contract', 'Nubia Telecom S.L.', 29.9, None, {date(2027, 12, 15): 'permanencia'}),
    'alarma': ('Alarmas Centinela, S.L.\nContrato de servicio de alarma\nFecha del contrato: 11/12/2026\nCuota: 34,00 €/mes más IVA\nPermanencia hasta el 10/12/2028\nPreaviso de baja: 30 días',
        'contract', 'Alarmas Centinela S.L.', 34.0, '2026-12-11', {date(2028, 12, 10): 'permanencia'}),
    'alquiler': ('CONTRATO DE ARRENDAMIENTO DE VIVIENDA\nEn Valdemar, a 14 de diciembre de 2026\nArrendadora: Inmuebles Tejada, S.L.\nArrendataria: Marina Soler Baeza\nEl contrato comienza el 1 de enero de 2027 y finaliza el 31 de diciembre de 2031.\nRenta mensual: 640,00 €, pagadera del 1 al 7 de cada mes.\nFianza: 640,00 €',
        'contract', 'Inmuebles Tejada S.L.', 640.0, '2026-12-14', {date(2027, 1, 7): '', date(2031, 12, 31): ''}),
    'garantia-comercial': ('Muebles Arce\nCERTIFICADO DE GARANTÍA\nModelo: Sillón Brisa\nN.º de serie 88-1120-XX\nFecha de compra: 05-12-2026\nGarantía comercial: 24 meses en estructura',
        'warranty', 'Muebles Arce', None, '2026-12-05', {date(2028, 12, 5): 'Sillón Brisa'}),
    'garantia-factura': ('Electro Valdemar, S.L.\nFACTURA A-2026/3312\nFecha: 12/12/2026\nLavadora Norda 8 kg   389,00\nRecogida de aparato antiguo   15,00\nTransporte   0,00\nBase imponible 333,88   IVA 21 % 70,12\nTOTAL FACTURA 404,00 €\nPagado con tarjeta\nGarantía legal de 3 años',
        'invoice|receipt', 'Electro Valdemar S.L.', 404.0, '2026-12-12', {date(2029, 12, 12): 'Lavadora'}),
    'tren': ('Ferrocarriles de Levante\nBillete electrónico\nLocalizador J8KQ2\nFecha de compra: 12/12/2026\nSalida: Valdemar 22/01/2027 07:05\nLlegada: Puerto 22/01/2027 09:50\nCoche 4 Plaza 11C\nPrecio 34,10 € IVA incluido',
        'receipt', 'Ferrocarriles de Levante', 34.1, '2026-12-12', {date(2027, 1, 22): '7:05'}),
    'embarque': ('Aerolínea Cierzo\nTARJETA DE EMBARQUE\nPasajero SOLER/MARINA\nVuelo CZ 0412\nFecha 13 MAR 2027\nVLC > BLQ\nEmbarque 07:05  Salida 07:40\nAsiento 14C Puerta B2',
        'receipt|other', 'Aerolínea Cierzo', None, None, {date(2027, 3, 13): '7:40'}),
    'ferry-en': ('Northern Isles Ferries\nBooking reference FF-22018\nOutbound: 5 April 2027, departs 09:30\nReturn: 9 April 2027, departs 17:00\n2 passengers, 1 car\nTotal paid £146.00',
        'receipt|other', 'Northern Isles Ferries', 146.0, None, {date(2027, 4, 5): '9:30', date(2027, 4, 9): '17:00'}),
    'extracto-tarjeta': ('Banco del Llano\nExtracto de tarjeta de crédito\nPeriodo: 21/11/2026 a 20/12/2026\nLímite de crédito 1.500,00 €\nTotal operaciones 412,18 €\nImporte a cargar 412,18 €\nFecha de cargo: 05/01/2027\nPago mínimo 41,22 €',
        'bank', 'Banco del Llano', 412.18, None, {date(2027, 1, 5): 'Pago'}),
    'extracto-cuenta': ('Banco del Llano\nEXTRACTO DE CUENTA CORRIENTE\nFecha   Fecha valor   Concepto   Importe   Saldo\n01/12/2026   01/12/2026   Nómina   1.985,40   3.120,55\n03/12/2026   04/12/2026   Recibo luz   -60,86   3.059,69\n15/12/2026   02/01/2027   Compra aplazada   -120,00   2.939,69\nSaldo final 2.939,69 €',
        'bank', 'Banco del Llano', None, None, {}),
    'recibo-devuelto': ('Banco del Llano\nAviso de devolución de recibo\nLe informamos de que el 16/12/2026 se devolvió el recibo de Gimnasio Ribera por 32,00 €.\nComisión de devolución 3,00 €\nSu cuenta corriente presentaba saldo insuficiente.',
        'bank', 'Banco del Llano', 32.0, '2026-12-16', {}),
    'recibo-alquiler': ('RECIBO DE ALQUILER N.º 12\nInmuebles Tejada, S.L.\nHe recibido de Marina Soler Baeza la cantidad de 640,00 €\nen concepto de renta del mes de diciembre de 2026\nValdemar, 3 de diciembre de 2026',
        'bill|receipt|contract', 'Inmuebles Tejada S.L.', 640.0, '2026-12-03', {}),
    'recibo-comunidad': ('Comunidad de propietarios Olivar 14\nRecibo 2027/01\nCuota ordinaria 62,00 €\nDerrama ascensor (3 de 12) 40,00 €\nTotal recibo 102,00 €\nVencimiento 10/01/2027',
        'bill', 'Comunidad de propietarios Olivar 14', 102.0, None, {date(2027, 1, 10): 'Pago'}),
    'junta': ('Comunidad de propietarios Olivar 14\nConvocatoria de junta general ordinaria\nMartes 19 de enero de 2027, a las 19:00 h en primera convocatoria y a las 19:30 h en segunda\nOrden del día: cuentas de 2026 (saldo 3.118,20 €) y presupuesto de 2027 (14.500,00 €)',
        'other', 'Comunidad de propietarios Olivar 14', None, None, {date(2027, 1, 19): '19:00'}),
    'dos-columnas': ('Talleres Miramar, S.L.            FACTURA 2026/0773\nC/ Río 3                          Fecha: 16/12/2026\n00000 Valdemar                    Vencimiento: 15/01/2027\nCIF B00000000                     Cliente: M. Soler\nConcepto                          Importe\nSustitución de embrague           420,00\nMano de obra                      180,00\nBase imponible                    600,00\nIVA 21 %                          126,00\nTOTAL                             726,00',
        'invoice', 'Talleres Miramar S.L.', 726.0, '2026-12-16', {date(2027, 1, 15): 'Pago'}),
    'columnas-sueltas': ('Papelera del Norte, S.A.\nFACTURA\nNúmero de factura\nFecha de factura\nFecha de vencimiento\nImporte total\nPN-2026-1180\n14/12/2026\n13/01/2027\n318,60 €',
        'invoice', 'Papelera del Norte S.A.', 318.6, '2026-12-14', {date(2027, 1, 13): 'Pago'}),
    'columnas-fechas': ('Aguas de Valdemar\nFactura 26-50021 del suministro de agua\nFecha de emisión: 11/12/2026      Fecha de cargo: 28/12/2026\nPeriodo: 10/10/2026 - 09/12/2026   Total: 33,40 €',
        'bill', 'Aguas de Valdemar', 33.4, '2026-12-11', {date(2026, 12, 28): 'Pago'}),
    'ocr-tique': ('FERRETERIA LA LLAVE\nFACTURA SlMPLIFICADA 4O18\nl9/12/2O26 11:2O\nTaladro percutor 750 W   ll0,75\nT0TAL   ll0,75 €',
        'receipt', 'Ferreteria la Llave', 110.75, '2026-12-19', {date(2029, 12, 19): 'Taladro'}),
    'ocr-factura': ('Gas del Llano\nFactura G-90455\nFecha de emisi6n: 14/12/2026\nlmporte t0tal: 7l,2O €\nFecha límite de pag0: l2/O1/2027',
        'bill|invoice', 'Gas del Llano', 71.2, '2026-12-14', {date(2027, 1, 12): 'Pago'}),
    'ocr-espacios': ('Farmacia Pinares\nTICKET 5518\nFecha : 21 / 12 / 2026\nCrema solar   18 , 40\nTiritas   3 , 10\nTOTAL :   21 , 50 €',
        'receipt', 'Farmacia Pinares', 21.5, '2026-12-21', {}),
    'nomina-columnas': ('Estudio Lindar, S.L.\nNÓMINA\nPeriodo: 01/11/2026 a 30/11/2026\nDEVENGOS                      DEDUCCIONES\nSalario base 1.900,00         Contingencias comunes 116,56\nPlus convenio 580,00          IRPF 15 % 372,00\nTotal devengado 2.480,00      Total a deducir 488,56\nLÍQUIDO A PERCIBIR            1.991,44 €',
        'payslip', 'Estudio Lindar S.L.', 1991.44, None, {}),
    'fecha-corta': ('Mensajería Rayo, S.L.\nFactura MR/55120\nFecha factura: 14-dic-26\nVencimiento: 15-ene-27\nPortes 38,00 €\nTotal factura 45,98 €',
        'invoice', 'Mensajería Rayo S.L.', 45.98, '2026-12-14', {date(2027, 1, 15): 'Pago'}),
    'itv': ('ITV Valmora\nInforme de inspección técnica\nMatrícula 0000 BBB\nFecha de inspección: 14/12/2026\nResultado: FAVORABLE\nVálida hasta: 14/12/2028\nTarifa 41,20 €',
        'vehicle', 'ITV Valmora', 41.2, None, {date(2028, 12, 14): 'ITV'}),
    'prueba-gratis': ('Cinemar\nTu prueba gratuita termina el 4 de enero de 2027.\nDespués se te cobrará 8,99 € al mes. Puedes cancelar la suscripción antes de esa fecha.',
        'subscription', '', 8.99, None, {date(2027, 1, 4): ''}),
    'factura-irpf': ('Marta Quiles Rey\nNIF 00000000T\nFactura 2026-31\nFecha: 15/12/2026\nTraducción técnica 1.000,00 €\nIVA 21 % 210,00 €\nRetención IRPF 15 % -150,00 €\nTotal a percibir 1.060,00 €\nPago por transferencia en 30 días',
        'invoice', 'Marta Quiles Rey', 1060.0, '2026-12-15', {}),
    'factura-anticipo': ('Reformas Tejar\nFactura RT-2026/88\nFecha de factura: 18/12/2026\nTotal factura 900,00 €\nAnticipo recibido -300,00 €\nPendiente de pago 600,00 €\nVencimiento: 20/01/2027',
        'invoice', 'Reformas Tejar', 600.0, '2026-12-18', {date(2027, 1, 20): 'Pago'}),
    'vado': ('AYUNTAMIENTO DE VALDEMAR\nTasa por entrada de vehículos (vado permanente) 2027\nLicencia 0118\nImporte a pagar: 74,30 €\nPeriodo de pago voluntario: 1 de febrero de 2027 a 31 de marzo de 2027\nDomiciliados: cargo el 15 de marzo de 2027',
        'tax', 'Ayuntamiento de Valdemar', 74.3, None, {date(2027, 3, 31): 'vado'}),
    'tique-vale': ('Moda Lince\nCalle del Puerto 8\nTICKET 00-5512   Caja 2\n21-12-26 17:40\nChaqueta impermeable     79,99\nVale descuento          -10,00\nTotal ticket             69,99\nTarjeta                  69,99\nPlazo de devolución: 30 días',
        'receipt', 'Moda Lince', 69.99, '2026-12-21', {date(2027, 1, 20): 'Chaqueta', date(2029, 12, 21): 'Chaqueta'}),
    'facture-gaz': ("Énergie du Val SAS\nFacture d'électricité n° 88-1102\nDate de la facture : 02/12/2026\nTotal HT 51,20 €\nTVA 10,24 €\nTotal TTC 61,44 €\nDate limite de paiement : 28/12/2026",
        'bill|invoice', 'Énergie du Val SAS', 61.44, '2026-12-02', {date(2026, 12, 28): 'Pago'}),
    'fatura-agua': ('Águas da Serra, S.A.\nFatura do serviço de água\nData: 03/12/2026\nConsumo 11 m3 14,20 €\nTotal com IVA 17,46 €\nVencimento: 30/12/2026',
        'bill|invoice', 'Águas da Serra S.A.', 17.46, '2026-12-03', {date(2026, 12, 30): 'Pago'}),
    'convocation-fr': ('Clinique du Parc\nConvocation\nVotre rendez-vous avec le Dr Morel aura lieu le jeudi 14 janvier 2027 à 14h15.',
        'other', 'Clinique du Parc', None, None, {date(2027, 1, 14): '14:15'}),
    'cita-cancelada': ('Clínica Veterinaria Las Dunas\nLa cita del 28/12/2026 queda cancelada. Le ofrecemos el lunes 11 de enero de 2027 a las 12:00 h.',
        'other', 'Clínica Veterinaria Las Dunas', None, None, {date(2027, 1, 11): '12:00'}),
    'ocr-luz': ('Luz del Llano Energía S.A.\nFactura LL26-9\nFecha emisi0n: O5/12/2O26\nlmporte total: 1O4,2l €\nCargo en cuenta: 3O/12/2O26',
        'bill|invoice', 'Luz del Llano Energía S.A.', 104.21, '2026-12-05', {date(2026, 12, 30): 'Pago'}),
    'seguro-nueva-prima': ('Seguros Peña Clara, S.A.\nAviso de renovación. Póliza hogar 88-1204\nVencimiento de la póliza: 28/02/2027\nPrima actual 210,00 €\nNueva prima 224,80 €',
        'insurance', 'Seguros Peña Clara S.A.', 224.8, None, {date(2027, 1, 28): 'cancelar', date(2027, 2, 28): 'enovación'}),
    'multa-abona-antes': ('AYUNTAMIENTO DE VALLSECA\nMulta de aparcamiento. Expediente 2026-MA-441\nImporte de la multa: 80,00 €\nSi abona antes del 8 de enero de 2027: 40,00 € (50 % de reducción)',
        'fine', 'Ayuntamiento de Vallseca', 80.0, None, {date(2027, 1, 8): ''}),
    'credit-note': ('Tall Pine Consulting LLC\nCREDIT NOTE CN-22\nDate: December 14, 2026\nRelated invoice: 10398\nTotal credited $310.00',
        'invoice', 'Tall Pine Consulting LLC', 310.0, '2026-12-14', {}),
    'factura-a-cuenta': ('Carpintería Robledo\nFactura 88/2026\nFecha 11/12/2026\nEstantería a medida 540,00 €\nIVA 21 % 113,40 €\nTotal 653,40 €\nEntregado a cuenta 200,00 €\nResta por pagar 453,40 €\nVence el 11/01/2027',
        'invoice', 'Carpintería Robledo', 653.4, '2026-12-11', {date(2027, 1, 11): 'Pago', date(2029, 12, 11): 'Estantería'}),
    'autocar': ('Autocares Brezo\nBillete n.º 8812\nEmitido el 20/12/2026\nValdemar 09/01/2027 06:45\nPuerto 09/01/2027 08:20\nAsiento 22\nImporte 11,40 €',
        'receipt', 'Autocares Brezo', 11.4, '2026-12-20', {date(2027, 1, 9): '6:45'}),
    'gimnasio-recibo': ('Gimnasio Ribera\nRecibo de socio n.º 118\nMes: enero 2027\nCuota 32,00 €\nSe cargará en cuenta el día 5 de enero de 2027',
        'bill|receipt', 'Gimnasio Ribera', 32.0, None, {date(2027, 1, 5): 'Pago'}),
    'fibra-alta': ('Nubia Telecom S.L.\nResumen de tu contrato de fibra y móvil\nAlta: 20/12/2026\nPrecio: 44,90 €/mes (IVA incl.)\nPermanencia: 24 meses desde el alta',
        'contract', 'Nubia Telecom S.L.', 44.9, None, {date(2028, 12, 20): 'permanencia'}),
    'becas-subsanar': ('CONSEJERÍA DE EDUCACIÓN\nResolución provisional de becas\nExpediente BEC-771\nDispone de cinco días hábiles desde la notificación para subsanar.\nNotificado el 21/12/2026',
        'official_notice', 'Consejería de Educación', None, None, {date(2026, 12, 29): ''}),
    'data-en': ('Data sheet\nStorage plan update\nYour data 12/01/2027 snapshot will be archived. No action is needed.',
        'other', '', None, None, {}),
    'tarjeta-liquidacion': ('Banco del Llano\nLiquidación de tarjeta\nOperaciones del 21/11/2026 al 20/12/2026\nTotal a cargar en cuenta 88,40 €\nSe cargará el 02/01/2027',
        'bank', 'Banco del Llano', 88.4, None, {date(2027, 1, 2): 'Pago'}),
    'presupuesto-gas': ('Fontanería Regato\nPresupuesto de instalación de gas natural\nFecha: 15/12/2026\nTotal 1.120,00 €\nOferta válida 15 días',
        'other', 'Fontanería Regato', 1120.0, '2026-12-15', {date(2026, 12, 30): 'presupuesto'}),
    'fontanero': ('Fontanería Regato, S.L.\nFactura 2026-61\nFecha: 15/12/2026\nReparación de tubería de agua 95,00 €\nIVA 19,95 €\nTotal 114,95 €\nPagado en efectivo',
        'invoice', 'Fontanería Regato S.L.', 114.95, '2026-12-15', {}),
    'basuras-rango': ('Ayuntamiento de Valdemar\nTasa de basuras 2027\nImporte 88,00 €\nPeriodo voluntario: 01/03/2027 - 30/04/2027',
        'tax', 'Ayuntamiento de Valdemar', 88.0, None, {date(2027, 4, 30): 'basuras'}),
    'optica': ('Óptica Mirador\nTICKET 118\n18/12/2026\nGafas graduadas 210,00\nDto 15 % -31,50\nA pagar 178,50 €\nEfectivo 180,00\nCambio 1,50',
        'receipt', 'Óptica Mirador', 178.5, '2026-12-18', {date(2029, 12, 18): 'Gafas'}),
    'invoice-part-paid': ('Brightline Studio Ltd\nINVOICE BL-2300\nInvoice date: 1 December 2026\nTotal £90.00\nAlready paid £40.00\nBalance due £50.00\nPlease pay by 5 January 2027',
        'invoice', 'Brightline Studio Ltd', 50.0, '2026-12-01', {date(2027, 1, 5): 'Pago'}),
    'moto-vence': ('Mutua Alborada\nTu póliza de moto M-5510 vence el 10/03/2027 y se renovará automáticamente.\nPrima 96,00 €',
        'insurance', 'Mutua Alborada', 96.0, None, {date(2027, 2, 10): 'cancelar', date(2027, 3, 10): 'enovación'}),
    'hotel-fr': ('Hôtel des Brumes\nConfirmation de réservation\nArrivée : 12/03/2027\nDépart : 14/03/2027\nTotal 160,00 €',
        'receipt|other', 'Hôtel des Brumes', 160.0, None, {date(2027, 3, 12): ''}),
    'museo': ('Museo del Faro\nVisita guiada\nEntrada general\nDomingo 10/01 a las 11:30\nPrecio 6,00 €',
        'receipt', 'Museo del Faro', 6.0, None, {date(2027, 1, 10): '11:30'}),
    'caldera-vto': ('Instaladora Peñas, S.L.\nFactura 77\nFecha: 10/12/26\nCaldera de condensación 1.450,00 €\nTotal 1.754,50 €\nForma de pago: domiciliación\nVto. 10/01/27',
        'invoice', 'Instaladora Peñas S.L.', 1754.5, '2026-12-10', {date(2027, 1, 10): 'Pago', date(2029, 12, 10): 'Caldera'}),
    'policia-local': ('Policía Local de Valdemar\nBoletín de denuncia 0091\nFecha de la denuncia: 20/12/2026\nImporte 100,00 €\nBonificado 50,00 €, si se paga en 20 días naturales desde la entrega de este boletín',
        'fine', 'Policía Local de Valdemar', 100.0, None, {date(2027, 1, 11): ''}),
    'ocr-farmacia': ('Farmacia Pinares\nFactura simplificada 881\n2O/12/2O26 1O:15\nJarabe infantil 7,9O\nT0TAL 7,9O €',
        'receipt', 'Farmacia Pinares', 7.9, '2026-12-20', {}),
    'codigos': ('Referencia L0T-50-OIL\nPieza IO.12\nModelo O5l\nNota interna sin fecha',
        'other', '', None, None, {}),
    'reserva-mesa': ('Trattoria Nube\nReserva para el sábado 09/01 a las 21:15, 6 personas',
        'other', 'Trattoria Nube', None, None, {date(2027, 1, 9): '21:15'}),
}


@pytest.mark.parametrize("name", HARD)
def test_a_hard_paper_says_what_it_is_and_leaves_its_days(name):
    text, kinds, who, amount, written, days = HARD[name]
    ex = run(text, today=TODAY, received=CAME)
    found = {d.date: d.title for d in ex.deadlines}
    assert ex.kind in kinds.split("|") and (ex.issuer.name, ex.amount) == (who, amount)
    assert written in (None, ex.issue_date)
    assert set(found) == set(days), found
    assert all(words.lower() in found[day].lower() for day, words in days.items()), found


def test_a_misread_figure_is_mended_in_its_place_and_quoted_as_it_is_printed():
    text = HARD["ocr-factura"][0]
    assert len(scan.mend(text)) == len(text)
    [day] = run(text, today=TODAY, received=CAME).deadlines
    assert (day.amount, day.evidence) == (71.2, "Fecha límite de pag0: l2/O1/2027")


@pytest.mark.parametrize("text", ["Referencia L0T-50-OIL, pieza IO.12", "Localizador J8KQ2 y contrato 7781-O", "Total 5 l, 10 kg", "Fila 1 , 20 butacas", "ES00 0000 0000 00", "v1.10.2", "Pagos 0l1"])
def test_codes_and_plain_words_are_not_mended(text):
    assert scan.mend(text) == text


def test_the_reduced_amount_goes_with_the_last_day_the_paper_writes_for_it():
    [day] = run(HARD["multa-fecha"][0], today=TODAY, received=CAME).deadlines
    assert day.amount == 45.0


@pytest.mark.parametrize("name", PAPERS)
def test_a_paper_leaves_its_days_and_no_other(name):
    text, days = PAPERS[name]
    found = {d.date: d.title for d in run(text, today=TODAY, received=CAME).deadlines}
    assert set(found) == set(days), found
    assert all(words.lower() in found[day].lower() for day, words in days.items()), found


def test_what_a_payslip_pays_is_what_reaches_the_account():
    assert run(PAPERS["nomina"][0], today=TODAY).amount == 1985.4


@pytest.mark.parametrize("name, kind, title", [
    ("notaria", "other", "Cita con Notaría R. Vidal"), ("informe-medico", "other", None), ("extracto-mov", "bank", None), ("examen", "other", None),
    ("ibi", "tax", "Ayuntamiento de Valdemar, IBI, 2027"), ("biblioteca", "other", None), ("internet-mail", "subscription", None)])
def test_a_word_in_passing_does_not_decide_what_a_paper_is(name, kind, title):
    ex = run(PAPERS[name][0], today=TODAY, received=CAME)
    assert ex.kind == kind and title in (None, ex.title)


def test_the_instalments_of_a_debt_are_payments_with_their_own_amount():
    ex = run(PAPERS["hacienda-aplazamiento"][0], today=TODAY)
    assert [(d.title, d.amount) for d in ex.deadlines] == [("Plazo 1 de 3: Agencia Tributaria", 118.4), ("Plazo 2 de 3: Agencia Tributaria", 118.9), ("Plazo 3 de 3: Agencia Tributaria", 119.4)]


@pytest.mark.parametrize("text, day, hour", [
    ("el martes 12 de enero a las 5 de la tarde", date(2027, 1, 12), "17:00"), ("el 12 de enero a las 17:30", date(2027, 1, 12), "17:30"),
    ("on Tuesday, January 19 at 4:15 pm", date(2027, 1, 19), "16:15"), ("el jueves 14/01/2027 a las 09.05 h", date(2027, 1, 14), "9:05")])
def test_a_notice_may_leave_the_year_out_and_say_the_hour_its_way(text, day, hour):
    [d] = run(f"Clínica Dental Sonríe\nTe recordamos tu cita {text}.", today=TODAY, received=CAME).deadlines
    assert (d.date, d.title) == (day, f"Cita con Clínica Dental Sonríe, {hour}")


def test_a_law_cited_without_its_year_is_no_date():
    ex = run("Ayuntamiento de Valdemar\nSegún la Ley 39/2015, de 1 de octubre, y el Decreto 7, de 3 de marzo, se le informa del censo de 2026.", today=TODAY, received=CAME)
    assert ex.deadlines == [] and ex.issue_date == ""


def test_papers_filed_before_get_the_days_that_were_not_read_once(svc):
    text = "Ayuntamiento de Valdemar\nImpuesto sobre Bienes Inmuebles (IBI)\nImporte: 318,22 €\nPeriodo voluntario de pago: del 1 de octubre al 30 de noviembre de 2026"
    doc = svc.engine.ingest_text("ibi", text, quiet=True)["document"]
    [day] = svc.store.doc_deadlines(doc["id"])
    svc.store.delete_deadline(day["id"])
    svc.store.update_document(doc["id"], title="El IBI de casa")
    assert svc.engine.housekeeping()["days_found"] == 1
    [day] = svc.store.doc_deadlines(doc["id"])
    assert (day["date"], day["kind"], day["amount"], day["title"]) == ("2026-11-30", "tax", 318.22, "Pago del IBI")
    assert svc.store.document(doc["id"])["title"] == "El IBI de casa"
    svc.store.delete_deadline(day["id"])
    assert svc.engine.housekeeping()["days_found"] == 0, "what the person takes away does not come back"


def test_the_last_day_of_the_whole_fine_does_not_hide_the_one_of_the_reduction():
    text = "Ayuntamiento de Valdemar\nMulta de tráfico. Boletín 771-22\nImporte 100,00 €\nImporte reducido 50,00 €\nFecha límite de pago: 26/02/2027"
    found = {d.date: d.amount for d in run(text, today=TODAY, received=CAME).deadlines}
    assert found == {date(2027, 1, 11): 50.0, date(2027, 2, 26): 100.0}
