# Voltrix

Plataforma de gestión empresarial construida con Django y PostgreSQL. Voltrix reúne organización, equipo y nómina en una misma aplicación, preparada para crecer con más procesos de empresa. El entorno se puede trasladar a otra computadora con Docker Compose; la base de datos y los archivos de empleados quedan en volúmenes privados.

## Tecnologías

- Python 3.12, Django 5.2 LTS y PostgreSQL 16.
- Django Auth con grupos por rol, bloqueo de acceso tras cinco intentos fallidos y TOTP para entrar a Administración.
- Plantillas Django, Bootstrap 5.3 y HTMX 2; los archivos de interfaz se incluyen localmente para funcionar sin CDN.
- Gunicorn, Nginx, Docker Compose, django-simple-history y django-environ.
- WeasyPrint para PDF, openpyxl para Excel y pytest-django para pruebas.

## Funciones incluidas

- Inicio de sesión con usuario o correo, grupos Administrador, RRHH, Contador, Supervisor, Programador y Empleado.
- Empresas, departamentos, puestos, empleados, contratos, cuentas, dependientes y documentos.
- Parámetros con fecha de vigencia y fuente; salarios mínimos, AFP/SFS/SRL/INFOTEP, ISR, conceptos, licencias, feriados y reglas de jornada/horas extra.
- Horas extra, ausencias, vacaciones, bonos, comisiones, ajustes y préstamos; las novedades que lo requieren pasan por aprobación.
- Cálculo quincenal, mensual y de regalía; el flujo de nómina es abierto → calculado → aprobado → cerrado.
- Historial de cambios, registros de auditoría, volantes PDF privados y exportación Excel.
- El Programador tiene acceso de lectura a usuarios, intentos de acceso y parámetros en el admin, sin acceso a salarios, cédulas ni nóminas.

Quedan fuera de la versión 1: envío automático a SUIR/DGII, pagos bancarios, aplicación móvil, prestaciones completas, Celery/Redis e integración con reloj de asistencia.

## Arranque en una computadora

Instala Docker Desktop con WSL 2. Desde PowerShell, en la raíz del repositorio:

```powershell
Copy-Item .env.example .env
```

En `.env`, reemplaza `SECRET_KEY` y `DB_PASSWORD` con valores privados antes de usar el sistema. No compartas ese archivo ni lo subas a Git. Luego ejecuta:

```powershell
docker compose up --build -d
docker compose exec web python manage.py migrate
docker compose exec web python manage.py createsuperuser
docker compose exec web python manage.py create_roles
docker compose exec web python manage.py load_reference_parameters
```

El contenedor ejecuta las migraciones al iniciar, así que el comando `migrate` sirve como comprobación explícita y no altera datos ya aplicados. Abre <http://localhost:8080/login/>. Al entrar por primera vez a `/admin/`, Django solicitará configurar una aplicación autenticadora TOTP; guarda también los códigos de recuperación en un lugar privado.

El admin permite crear usuarios y asignarles un grupo. Para Empleado, enlaza la cuenta con su registro de personal. El rol Programador necesita enrolar TOTP antes de abrir el panel técnico de Django.

## Nómina de prueba

1. Crea empresa, departamentos, puestos, empleados y contratos.
2. Revisa los parámetros vigentes en **Parámetros**. Configura divisores de jornada y multiplicadores antes de cargar horas extra o ausencias sin sueldo.
3. Registra y aprueba novedades.
4. Crea un período que corresponda con la frecuencia pactada en cada contrato.
5. RRHH calcula. Un Contador revisa, aprueba y cierra la nómina.
6. Descarga el resumen Excel y consulta el volante PDF de un período cerrado.

Para revisar resultados sin iniciar sesión, ejecuta las pruebas dentro de la red de Compose:

```powershell
docker compose exec web pytest -q
docker compose exec web python manage.py check
```

`docker compose exec web pytest` usa el nombre de host `db`, disponible dentro de Docker. Si ejecutas pruebas directamente desde Windows, configura un `DATABASE_URL` local distinto.

## Parámetros legales y límites del cálculo

`load_reference_parameters` carga referencias TSS para 2026 desde el 1 de febrero y escalas de ISR para 2026 y 2027. **No carga topes TSS de 2027**; agrega los publicados por TSS antes de calcular nóminas de ese año. Toda cifra debe compararse con TSS, DGII y asesoría laboral/fiscal antes de pagar.

El ISR proyecta el ingreso del período por 12 o 24 pagos, como aproxima la planificación; no reemplaza SUIR/IR-3 ni contempla cada caso individual. La regalía toma un doceavo de remuneración ordinaria en nóminas cerradas anteriores a la fecha de pago (hasta el 20 de diciembre). La app registra días de vacaciones, pero no liquida automáticamente vacaciones ni prestaciones laborales. El divisor mensual, multiplicadores, tratamiento de conceptos y tasas SRL deben revisarse para cada empresa.

## Cambiar de computadora y conservar datos

El código y la configuración de contenedores son transportables. En la computadora nueva, copia la carpeta completa, crea un `.env` nuevo a partir de `.env.example` y ejecuta `docker compose up --build -d`. Un `.env` nuevo crea otra base vacía: para conservar la nómina, respalda PostgreSQL antes de cambiar de equipo.

Crear un respaldo desde PowerShell:

```powershell
docker compose exec -T db pg_dump --clean --if-exists -U nomina_user nomina_rd > backup.sql
```

Copia `backup.sql` mediante un medio privado y protegido. En la computadora nueva, arranca Compose para crear la base vacía, detén el servicio web y restaura el respaldo; luego vuelve a iniciarlo:

```powershell
Get-Content .ackup.sql | docker compose exec -T db psql -U nomina_user -d nomina_rd
```

No compartas respaldos ni archivos con datos personales. `docker compose down` conserva los volúmenes; `docker compose down -v` los borra.

## Comandos útiles

```powershell
docker compose logs -f web
docker compose ps
docker compose down
docker compose up --build -d
```

El Compose incluido es para desarrollo local por HTTP. Antes de exponerlo en una red pública hay que configurar HTTPS, hosts/orígenes reales, `DEBUG=0`, secretos de producción, red privada para Administración, copias externas cifradas y ejecutar `python manage.py check --deploy`.
