create table if not exists public.asistencia_estudiantes (
    dni text primary key,
    nombres text not null,
    apellidos text not null,
    grado text not null,
    seccion text not null,
    activo boolean not null
);

create table if not exists public.asistencia_registros (
    id bigint primary key,
    estudiante_dni text not null references public.asistencia_estudiantes (dni),
    fecha_hora timestamptz not null,
    metodo text not null check (metodo in ('BARRAS', 'DNI')),
    estado text not null check (estado in ('PUNTUAL', 'TARDANZA', 'FALTA', 'ANULADO')),
    supervisor_id bigint
);

alter table public.asistencia_estudiantes enable row level security;
alter table public.asistencia_registros enable row level security;

revoke all on public.asistencia_estudiantes, public.asistencia_registros from anon, authenticated;
grant select, insert, update on public.asistencia_estudiantes, public.asistencia_registros to service_role;
