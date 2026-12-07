"use client";

import { MiniCalendar } from "@/components/mini-calendar";
import { MyListCard } from "@/components/today-cards";
import { PageHeader } from "@/components/page-header";
import { TermProgress } from "@/components/today/term-progress";
import { Agenda } from "@/components/today/agenda";
import { Attention } from "@/components/today/attention";
import { GetStarted } from "@/components/today/get-started";
import { YourDay } from "@/components/today/your-day";
import { useCohort } from "@/lib/store";
import { followUpsOf } from "@/lib/notes";
import { usePersonalItems } from "@/lib/personal";
import { useProfile } from "@/lib/profile";

export default function DashboardPage() {
  const { data } = useCohort();
  const { profile } = useProfile();
  const personal = usePersonalItems();
  const followUps = followUpsOf(data);

  return (
    <>
      <PageHeader
        title={profile ? `Hi, ${profile.name.split(" ")[0]}` : "Hi"}
      />

      <GetStarted />

      {/*
        Who needs you and your day; calendar, list and progress on the right.
      */}
      <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_22rem]">
        <div className="flex min-w-0 flex-col gap-5">
          <div className="grid gap-5 lg:grid-cols-[minmax(0,1.25fr)_minmax(0,1fr)]">
            <Attention className="min-w-0" />
            <div className="flex min-w-0 flex-col gap-5">
              <YourDay />
              <Agenda />
            </div>
          </div>
        </div>
        <div className="grid min-w-0 gap-5 md:grid-cols-2 xl:flex xl:flex-col">
          <MiniCalendar />
          <MyListCard personal={personal} followUps={followUps} />
          <TermProgress />
        </div>
      </div>
    </>
  );
}
