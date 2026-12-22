"""Everyday papers, all invented, each with the days it must leave noted and with none it should not.

Most were written before the rules that read them, to find what was missing. Add yours here when Kafka reads one wrong."""

from datetime import date

import pytest
from helpers import run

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
